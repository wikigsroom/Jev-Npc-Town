"""Deterministic 0.5m navigation and continuous 2D footprint collision.

The world has true 3D rendering but a single walkable floor. No rigid-body
simulation is needed for the semantic walls, doors and furniture.
"""
from __future__ import annotations
import heapq
import math

CELL = .5
BOUND = 31.0
RADIUS = .20


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def in_building(x, z, b, margin=0):
    return abs(x - b["x"]) < b["w"] / 2 + margin and abs(z - b["z"]) < b["d"] / 2 + margin


def object_anchor(obj):
    r = math.radians(obj.get("rotation", 0))
    distance_front = obj["d"] / 2 + .42
    return [obj["x"] + math.sin(r) * distance_front, obj["z"] + math.cos(r) * distance_front]


class Navigation:
    def __init__(self, world):
        self.world = world
        self.version = 0
        self._cache = {}

    def rebuild(self):
        self.version += 1
        self._cache.clear()
        self._buckets = {}
        for obj in self.world.objects.values():
            r = max(obj['w'],obj['d'])/2+RADIUS+.1
            for gx in range(math.floor((obj['x']-r)/3),math.floor((obj['x']+r)/3)+1):
                for gz in range(math.floor((obj['z']-r)/3),math.floor((obj['z']+r)/3)+1):
                    self._buckets.setdefault((gx,gz),[]).append(obj)

    def allowed(self, actor, b):
        if b["kind"] != "house":
            return True
        hh = self.world.households.get(actor.get("household"), {})
        return (hh.get("home") == b["id"] or actor.get("permissions", {}).get(b["id"], 0) > self.world.time
                or in_building(actor["x"], actor["z"], b, -.1))

    def walkable(self, x, z, actor, ignore_object=None):
        if not math.isfinite(x + z) or abs(x) > BOUND or abs(z) > BOUND:
            return False
        for b in self.world.buildings.values():
            dx, dz = x - b["x"], z - b["z"]
            hw, hd = b["w"] / 2, b["d"] / 2
            if abs(dx) > hw + RADIUS + .15 or abs(dz) > hd + RADIUS + .15:
                continue
            if in_building(x, z, b, -RADIUS) and not self.allowed(actor, b):
                return False
            wall = RADIUS + .12
            if abs(abs(dx) - hw) < wall and abs(dz) <= hd + wall:
                return False
            if abs(dz + hd) < wall and abs(dx) <= hw + wall:
                return False
            if abs(dz - hd) < wall and abs(dx) <= hw + wall and abs(dx) > .72:
                return False
            if abs(dz - hd) < wall and abs(dx) <= .72 and not self.allowed(actor, b):
                # A household can move while a member is crossing its old door.
                # Permit outward steps from that threshold, never inward entry.
                front=b['z']+hd
                exiting=(abs(actor['x']-b['x'])<=.72 and abs(actor['z']-front)<wall
                         and z>=actor['z'] and z>=front-RADIUS)
                if not exiting:return False
        for obj in self._buckets.get((math.floor(x/3),math.floor(z/3)),[]):
            if obj["id"] == ignore_object or not obj.get("solid", True):
                continue
            dx, dz = x - obj["x"], z - obj["z"]
            r = math.radians(obj.get("rotation", 0))
            lx, lz = dx * math.cos(r) - dz * math.sin(r), dx * math.sin(r) + dz * math.cos(r)
            if abs(lx) < obj["w"] / 2 + RADIUS and abs(lz) < obj["d"] / 2 + RADIUS:
                return False
        return True

    def segment_clear(self, start, end, actor):
        length = distance(start, end)
        n = max(1, math.ceil(length / .15))
        return all(self.walkable(start[0] + (end[0]-start[0]) * i/n,
                                 start[1] + (end[1]-start[1]) * i/n, actor) for i in range(1, n+1))

    def path(self, actor, target):
        sx, sz = actor["x"], actor["z"]
        if not self.walkable(target[0], target[1], actor):
            return None
        if self.segment_clear([sx, sz], target, actor):
            return [list(target)]
        start = (round(sx / CELL), round(sz / CELL))
        goal = (round(target[0] / CELL), round(target[1] / CELL))
        if not self.walkable(goal[0]*CELL, goal[1]*CELL, actor):
            neighbors = [(goal[0]+dx, goal[1]+dz) for dx in (-1,0,1) for dz in (-1,0,1)]
            valid = [v for v in neighbors if self.walkable(v[0]*CELL, v[1]*CELL, actor)
                     and self.segment_clear([v[0]*CELL,v[1]*CELL], target, actor)]
            if not valid:
                return None
            goal = min(valid, key=lambda v: distance([v[0]*CELL,v[1]*CELL], target))
        heap, came, cost = [(0.0, start)], {}, {start: 0.0}
        visited = 0
        while heap and visited < 18000:
            _, current = heapq.heappop(heap)
            if current == goal:
                points = []
                while current != start:
                    points.append([current[0]*CELL, current[1]*CELL])
                    current = came[current]
                points.reverse()
                points.append(list(target))
                # A* grid start can be offset from the exact continuous location.
                if points and not self.segment_clear([sx,sz], points[0], actor):
                    if self.walkable(start[0]*CELL, start[1]*CELL, actor) and self.segment_clear([sx,sz], [start[0]*CELL,start[1]*CELL], actor):
                        points.insert(0, [start[0]*CELL,start[1]*CELL])
                    else:
                        return None
                return points
            visited += 1
            for dx,dz in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                nxt = (current[0]+dx, current[1]+dz)
                if not self.walkable(nxt[0]*CELL, nxt[1]*CELL, actor):
                    continue
                if dx and dz and (not self.walkable(current[0]*CELL+dx*CELL,current[1]*CELL,actor)
                                  or not self.walkable(current[0]*CELL,current[1]*CELL+dz*CELL,actor)):
                    continue
                step = math.hypot(dx,dz)
                g = cost[current]+step
                if g < cost.get(nxt, float("inf")):
                    cost[nxt], came[nxt] = g, current
                    heuristic = math.hypot(nxt[0]-goal[0],nxt[1]-goal[1])
                    heapq.heappush(heap,(g+heuristic,nxt))
        return None

    def move(self, actor, dx, dz, amount):
        length = math.hypot(dx,dz)
        if length <= 1e-8:
            return False
        dx, dz = dx/length*amount, dz/length*amount
        moved = False
        for mx,mz in ((dx,dz),(dx,0),(0,dz)):
            if mx == 0 and mz == 0:
                continue
            if self.segment_clear([actor["x"],actor["z"]], [actor["x"]+mx,actor["z"]+mz], actor):
                actor["x"] += mx
                actor["z"] += mz
                actor["heading"] = math.atan2(mx,mz)
                moved = True
                break
        return moved
