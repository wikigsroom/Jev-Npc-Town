"""Native Windows budgets for this game's process tree, never other apps.

The kernel job limits committed memory to 8 decimal GB (below the 10 GB
product ceiling). Working sets, including mapped/shared pages, are measured
separately; 8 GB or low host headroom triggers model release and a saved pause.
"""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import threading
import time
import uuid

GB = 1_000_000_000
CEILING = 10 * GB
COMMIT_LIMIT = 8 * GB
SOFT_LIMIT = 7_500_000_000
LOAD_RESERVE = 6 * GB


class MemoryBudgetError(RuntimeError):
    pass


class BasicLimits(C.Structure):
    _fields_ = [('ProcessTime', C.c_longlong), ('JobTime', C.c_longlong),
                ('Flags', W.DWORD), ('MinWS', C.c_size_t), ('MaxWS', C.c_size_t),
                ('Processes', W.DWORD), ('Affinity', C.c_size_t),
                ('Priority', W.DWORD), ('Scheduling', W.DWORD)]


class IOStats(C.Structure):
    _fields_ = [(name, C.c_ulonglong) for name in
                ('Reads', 'Writes', 'Other', 'ReadBytes', 'WriteBytes', 'OtherBytes')]


class JobLimits(C.Structure):
    _fields_ = [('Basic', BasicLimits), ('IO', IOStats),
                ('ProcessMemory', C.c_size_t), ('JobMemory', C.c_size_t),
                ('PeakProcessMemory', C.c_size_t), ('PeakJobMemory', C.c_size_t)]


class MemoryInfo(C.Structure):
    _fields_ = [('cb', W.DWORD), ('Faults', W.DWORD)] + [
        (name, C.c_size_t) for name in ('PeakWS', 'WS', 'PeakPaged', 'Paged',
                                      'PeakNonPaged', 'NonPaged', 'Pagefile', 'PeakPagefile', 'Private')]


class HostMemory(C.Structure):
    _fields_ = [('Length', W.DWORD), ('Load', W.DWORD)] + [
        (name, C.c_ulonglong) for name in ('TotalPhys', 'AvailPhys', 'TotalPage', 'AvailPage',
                                         'TotalVirtual', 'AvailVirtual', 'AvailExtendedVirtual')]


class PerformanceInfo(C.Structure):
    _fields_ = [('cb', W.DWORD)] + [(name, C.c_size_t) for name in
        ('CommitTotal', 'CommitLimit', 'CommitPeak', 'PhysicalTotal', 'PhysicalAvailable',
         'SystemCache', 'KernelTotal', 'KernelPaged', 'KernelNonpaged', 'PageSize')] + [
        (name, W.DWORD) for name in ('Handles', 'Processes', 'Threads')]


class ProcessEntry(C.Structure):
    _fields_ = [('Size', W.DWORD), ('Usage', W.DWORD), ('Pid', W.DWORD),
                ('Heap', C.c_size_t), ('Module', W.DWORD), ('Threads', W.DWORD),
                ('Parent', W.DWORD), ('Priority', W.LONG), ('Flags', W.DWORD),
                ('Name', W.WCHAR * 260)]


class JobPids(C.Structure):
    _fields_ = [('Assigned', W.DWORD), ('Count', W.DWORD), ('Pids', C.c_size_t * 64)]


def descendant_pids(root, entries, created_at):
    """A reused parent PID does not make an older process our descendant."""
    birth = created_at(root)
    if birth is None:
        return []
    found = [root]; births = {root: birth}
    for parent in found:
        for pid, (reported_parent, _) in entries.items():
            if reported_parent != parent or pid in births:
                continue
            child_birth = created_at(pid)
            if child_birth is not None and child_birth >= births[parent]:
                found.append(pid); births[pid] = child_birth
    return found


class WindowsMemory:
    def __init__(self):
        if os.name != 'nt':
            raise MemoryBudgetError('此版本的内存硬限制需要原生 Windows。')
        self.k = C.WinDLL('kernel32', use_last_error=True)
        self.p = C.WinDLL('psapi', use_last_error=True)
        signatures = {
            'CreateJobObjectW': ([C.c_void_p, W.LPCWSTR], W.HANDLE),
            'OpenJobObjectW': ([W.DWORD, W.BOOL, W.LPCWSTR], W.HANDLE),
            'GetCurrentProcess': ([], W.HANDLE),
            'DuplicateHandle': ([W.HANDLE, W.HANDLE, W.HANDLE, C.POINTER(W.HANDLE), W.DWORD, W.BOOL, W.DWORD], W.BOOL),
            'SetInformationJobObject': ([W.HANDLE, C.c_int, C.c_void_p, W.DWORD], W.BOOL),
            'QueryInformationJobObject': ([W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p], W.BOOL),
            'AssignProcessToJobObject': ([W.HANDLE, W.HANDLE], W.BOOL),
            'IsProcessInJob': ([W.HANDLE, W.HANDLE, C.POINTER(W.BOOL)], W.BOOL),
            'OpenProcess': ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
            'GetExitCodeProcess': ([W.HANDLE, C.POINTER(W.DWORD)], W.BOOL),
            'GetProcessTimes': ([W.HANDLE, C.POINTER(W.FILETIME), C.POINTER(W.FILETIME),
                                 C.POINTER(W.FILETIME), C.POINTER(W.FILETIME)], W.BOOL),
            'CloseHandle': ([W.HANDLE], W.BOOL),
            'CreateToolhelp32Snapshot': ([W.DWORD, W.DWORD], W.HANDLE),
            'Process32FirstW': ([W.HANDLE, C.POINTER(ProcessEntry)], W.BOOL),
            'Process32NextW': ([W.HANDLE, C.POINTER(ProcessEntry)], W.BOOL),
            'GlobalMemoryStatusEx': ([C.POINTER(HostMemory)], W.BOOL),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(self.k, name); fn.argtypes = args; fn.restype = result
        self.p.GetProcessMemoryInfo.argtypes = [W.HANDLE, C.POINTER(MemoryInfo), W.DWORD]
        self.p.GetProcessMemoryInfo.restype = W.BOOL
        self.p.GetPerformanceInfo.argtypes = [C.POINTER(PerformanceInfo), W.DWORD]
        self.p.GetPerformanceInfo.restype = W.BOOL

    @staticmethod
    def checked(ok):
        if not ok:
            raise C.WinError(C.get_last_error())
        return ok

    def tree(self, root):
        snap = self.k.CreateToolhelp32Snapshot(2, 0)
        if snap == C.c_void_p(-1).value:
            raise C.WinError(C.get_last_error())
        entries = {}; row = ProcessEntry(); row.Size = C.sizeof(row)
        try:
            more = self.k.Process32FirstW(snap, C.byref(row))
            while more:
                entries[row.Pid] = (row.Parent, row.Name)
                more = self.k.Process32NextW(snap, C.byref(row))
        finally:
            self.k.CloseHandle(snap)
        return descendant_pids(root, entries, self.created_at), entries

    def created_at(self, pid):
        handle = self.k.OpenProcess(0x1000, False, pid)
        if not handle:
            return None
        try:
            created, exited, kernel, user = (W.FILETIME() for _ in range(4))
            if not self.k.GetProcessTimes(handle, C.byref(created), C.byref(exited),
                                         C.byref(kernel), C.byref(user)):
                return None
            return (created.dwHighDateTime << 32) | created.dwLowDateTime
        finally:
            self.k.CloseHandle(handle)

    def process(self, pid):
        handle = self.k.OpenProcess(0x1000 | 0x10, False, pid)
        if not handle:
            return None
        try:
            code=W.DWORD()
            if not self.k.GetExitCodeProcess(handle,C.byref(code)) or code.value!=259:
                return None
            info = MemoryInfo(); info.cb = C.sizeof(info)
            if not self.p.GetProcessMemoryInfo(handle, C.byref(info), C.sizeof(info)):
                return None
            return {'pid': pid, 'private_bytes': info.Private, 'working_set_bytes': info.WS,
                    'peak_working_set_bytes': info.PeakWS}
        finally:
            self.k.CloseHandle(handle)

    def host(self):
        host = HostMemory(); host.Length = C.sizeof(host)
        perf = PerformanceInfo(); perf.cb = C.sizeof(perf)
        self.checked(self.k.GlobalMemoryStatusEx(C.byref(host)))
        self.checked(self.p.GetPerformanceInfo(C.byref(perf), C.sizeof(perf)))
        return {'available_physical_bytes': host.AvailPhys,
                'available_commit_bytes': (perf.CommitLimit - perf.CommitTotal) * perf.PageSize}


def admission_error(sample):
    host = sample['host']
    if min(host['available_physical_bytes'], host['available_commit_bytes']) < LOAD_RESERVE:
        return '内存保护：加载本地 JEV 前需要至少 6 GB 可用物理内存和系统提交空间。请关闭不用的应用后重试。'
    if max(sample['private_bytes'], sample['working_set_bytes']) > 2 * GB:
        return '内存保护：游戏当前占用过高，暂不加载 JEV。请保存后重新打开小镇。'
    return None


def pressure_error(sample):
    if max(sample['private_bytes'], sample['working_set_bytes']) >= SOFT_LIMIT:
        return '内存保护：游戏接近内存预算，已暂停小镇并释放本地 JEV。'
    host = sample['host']
    if host['available_physical_bytes'] < 1_500_000_000 or host['available_commit_bytes'] < 2 * GB:
        return '内存保护：系统剩余内存不足，已暂停小镇并释放本地 JEV。'
    return None


def bootstrap_desktop(desktop_pid):
    """Run synchronously before Electron becomes ready or starts GPU/renderers.

    Duplicate the job handle into its owner so the limit survives this tiny
    helper's exit. Every subsequent Electron/backend child inherits the job.
    """
    native = WindowsMemory()
    pids, entries = native.tree(desktop_pid)
    if os.getpid() not in pids or entries.get(desktop_pid, (0, ''))[1].lower() not in {'electron.exe','jev-npc.exe'}:
        raise MemoryBudgetError('内存限制只允许绑定启动本助手的游戏进程。')
    job_name = 'Local\\JEV-NPC-memory-' + uuid.uuid4().hex
    job = native.checked(native.k.CreateJobObjectW(None, job_name))
    jobs = [(job_name, job)]
    baseline = sum((native.process(pid) or {}).get('private_bytes', 0) for pid in pids)
    limits = JobLimits(); limits.Basic.Flags = 0x200 | 0x8
    limits.Basic.Processes = 12; limits.JobMemory = COMMIT_LIMIT - baseline
    native.checked(native.k.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits)))
    for pid in pids:
        handle = native.checked(native.k.OpenProcess(0x1000 | 0x100 | 0x1, False, pid))
        try:
            if not native.k.AssignProcessToJobObject(job, handle):
                # A Chromium GPU/utility may already belong to its sandbox job.
                # Give it a separate bounded job, subtracting that entire budget
                # from the main job. Their SUM still has the same 8 GB ceiling.
                if pid == desktop_pid:
                    raise C.WinError(C.get_last_error())
                part_name = job_name + '-' + str(pid)
                part = native.checked(native.k.CreateJobObjectW(None, part_name))
                part_limit = JobLimits(); part_limit.Basic.Flags = 0x200 | 0x8
                part_limit.Basic.Processes = 2; part_limit.JobMemory = 500_000_000
                native.checked(native.k.SetInformationJobObject(part, 9, C.byref(part_limit), C.sizeof(part_limit)))
                native.checked(native.k.AssignProcessToJobObject(part, handle))
                jobs.append((part_name, part))
                limits.JobMemory -= part_limit.JobMemory
                if limits.JobMemory < 6 * GB:
                    raise MemoryBudgetError('启动时已有过多游戏子进程，无法保留本地模型预算。')
                native.checked(native.k.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits)))
        finally:
            native.k.CloseHandle(handle)
    owner = native.checked(native.k.OpenProcess(0x40, False, desktop_pid))
    try:
        for _, group in jobs:
            duplicate = W.HANDLE()
            native.checked(native.k.DuplicateHandle(native.k.GetCurrentProcess(), group, owner,
                                                    C.byref(duplicate), 0, False, 2))
    finally:
        native.k.CloseHandle(owner)
        for _, group in jobs:native.k.CloseHandle(group)
    return {'memory_job':'|'.join(name for name,_ in jobs),'commit_budget_bytes':COMMIT_LIMIT,'ceiling_bytes':CEILING}


class MemoryGuard:
    def __init__(self, log_dir, desktop_pid=None, job_name=None):
        self.native = WindowsMemory()
        self.root = desktop_pid or os.getpid()
        pids, entries = self.native.tree(self.root)
        if os.getpid() not in pids or (desktop_pid and entries.get(desktop_pid, (0, ''))[1].lower()
                                      not in {'electron.exe', 'jev-npc.exe'}):
            raise MemoryBudgetError('拒绝对不属于本次游戏的进程设置内存限制。')
        limits = JobLimits()
        if job_name:
            self.jobs=[];total_limit=0
            for name in job_name.split('|'):
                group = self.native.checked(self.native.k.OpenJobObjectW(0x1F003F, False, name))
                self.jobs.append(group)
                self.native.checked(self.native.k.QueryInformationJobObject(group, 9, C.byref(limits), C.sizeof(limits), None))
                if not limits.Basic.Flags & 0x200 or not 0 < limits.JobMemory <= COMMIT_LIMIT:
                    raise MemoryBudgetError('启动器没有提供有效的内存硬限制。')
                total_limit += limits.JobMemory
            if total_limit > COMMIT_LIMIT:raise MemoryBudgetError('合计内存预算无效。')
            self.job=self.jobs[0]
            self.initial_private = COMMIT_LIMIT - total_limit
        else:
            self.job = self.native.checked(self.native.k.CreateJobObjectW(None, None))
            self.jobs = [self.job]
            initial = [self.native.process(pid) for pid in pids]
            self.initial_private = sum(row['private_bytes'] for row in initial if row)
            # Windows only charges new commits; reserve earlier allocations too.
            limits.Basic.Flags = 0x200 | 0x8
            limits.Basic.Processes = 12
            limits.JobMemory = max(GB, COMMIT_LIMIT - self.initial_private)
            self.native.checked(self.native.k.SetInformationJobObject(self.job, 9, C.byref(limits), C.sizeof(limits)))
        for pid in pids:
            handle = self.native.k.OpenProcess(0x1000 | 0x100 | 0x1, False, pid)
            if not handle:
                if self.native.process(pid) is None:
                    continue
                raise C.WinError(C.get_last_error())
            try:
                inside = W.BOOL()
                for group in self.jobs:
                    self.native.checked(self.native.k.IsProcessInJob(handle, group, C.byref(inside)))
                    if inside.value:break
                if not inside.value:
                    if job_name:
                        raise MemoryBudgetError('游戏子进程未继承内存限制：' + str(pid))
                    self.native.checked(self.native.k.AssignProcessToJobObject(self.job, handle))
            finally:
                self.native.k.CloseHandle(handle)
        self.peak_private = self.peak_ws = 0
        self.reason = None; self.latest = {}; self.lock = threading.Lock()
        self.stop = threading.Event()
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        self.logger = logging.Logger('jev-memory')
        handler = RotatingFileHandler(Path(log_dir) / 'memory.jsonl', maxBytes=2_000_000, backupCount=2, encoding='utf-8')
        self.logger.addHandler(handler)
        self.sample()
        self.thread = threading.Thread(target=self._monitor, name='jev-memory-budget', daemon=True)
        self.thread.start()

    def sample(self):
        pids=set();groups=[]
        for group in self.jobs:
            members = JobPids()
            self.native.checked(self.native.k.QueryInformationJobObject(group, 3, C.byref(members), C.sizeof(members), None))
            pids.update(members.Pids[:members.Count])
            limits = JobLimits()
            self.native.checked(self.native.k.QueryInformationJobObject(group, 9, C.byref(limits), C.sizeof(limits), None))
            groups.append({'commit_limit_bytes':limits.JobMemory,'peak_commit_bytes':limits.PeakJobMemory,'pids':list(members.Pids[:members.Count])})
        rows = [self.native.process(pid) for pid in sorted(pids)]
        rows = [row for row in rows if row]
        private = sum(row['private_bytes'] for row in rows)
        ws = sum(row['working_set_bytes'] for row in rows)
        with self.lock:
            self.peak_private = max(self.peak_private, private)
            self.peak_ws = max(self.peak_ws, ws)
            self.latest = {'protected': True, 'ceiling_bytes': CEILING, 'commit_budget_bytes': COMMIT_LIMIT,
                'kernel_commit_limit_bytes': sum(g['commit_limit_bytes'] for g in groups),
                'kernel_peak_commit_bytes': sum(g['peak_commit_bytes'] for g in groups), 'groups':groups,
                'pre_assignment_private_bytes': self.initial_private, 'soft_limit_bytes': SOFT_LIMIT,
                'owner_alive':any(row['pid']==self.root for row in rows),
                'private_bytes': private, 'working_set_bytes': ws, 'peak_private_bytes': self.peak_private,
                'peak_working_set_bytes': self.peak_ws, 'host': self.native.host(), 'processes': rows,
                'sample_interval_ms': 200}
            return dict(self.latest)

    def _monitor(self):
        count = 0
        while not self.stop.wait(.2):
            try:
                sample = self.sample()
                reason = pressure_error(sample)
                if reason:
                    self.reason = reason
                count += 1
                if count % 5 == 0 or reason:
                    self.logger.info(json.dumps({'time': time.time(), **sample, 'reason': self.reason}))
            except Exception as exc:
                self.reason = '内存保护监测失效，已暂停本地推理：' + str(exc)

    def admit_model(self):
        problem = admission_error(self.sample())
        if problem:
            raise MemoryBudgetError(problem)
        self.reason = None

    def status(self):
        with self.lock:
            return {**self.latest, 'reason': self.reason}

    def close(self):
        self.stop.set(); self.thread.join(timeout=1)
        for handler in self.logger.handlers:
            handler.close()
        for group in self.jobs:self.native.k.CloseHandle(group)
