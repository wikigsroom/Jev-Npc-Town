export type Stage='infant'|'toddler'|'child'|'teen'|'adult'|'elder';
export interface Person {
  id:string;name:string;sex:string;stage:Stage;age:number;alive:boolean;presence:string;appearance:number;color:string;
  household:string|null;x:number;z:number;heading:number;moving:boolean;health:number;stress:number;
  needs:Record<string,number>;skills:Record<string,number>;traits:Record<string,number>;
  career:{job:string|null;level:number;hours:number;retired:boolean;earned:number};
  education:{attendance:number;completed:boolean;grade:number};parents:string[];children:string[];guardians:string[];partner:string|null;
  pregnancy:{due:number}|null;memories:string[];relations:Record<string,number>;mood_effects:{kind:string;until:number}[];
  milestones:{key:string;time:number;text:string}[];action:Action|null;bed:string|null;community_care?:boolean;
  queue:{id:string;kind:string;target:string|null;name:string;source:string}[];
  interests:Record<string,number>;interest_focus:string;selected_goal:string;
  goals:{kind:string;text?:string;completed:boolean}[];
}
export interface Action {id:string;kind:string;name:string;phase:string;target:string|number[]|null;elapsed:number;duration:number;source:string;destination:number[];}
export interface Building {id:string;kind:string;name:string;x:number;z:number;w:number;d:number;color:string;}
export interface Prop {id:string;kind:string;name:string;building:string|null;x:number;z:number;w:number;d:number;rotation:number;assigned:string|null;protected:string[];version:number;users:string[];}
export interface Household {id:string;home:string|null;members:string[];money:number;food:number;meals:number;reserved_money:number;autonomous:boolean;}
export interface Event {id:string;time:number;kind:string;text:string;subjects:string[];public:boolean;}
export interface ThoughtPreview {id:string;actor:string;submitted:number;updated:number;revision:number;status:string;source:string;source_label:string;chosen_label:string|null;summary:string;reason:string;}
export interface DecisionRecord extends ThoughtPreview {
  name:string;order:number;time:number;kind:string;chosen:string|null;question:string;context:string;logic_notes:string[];
  candidates:{id:string;label:string;text?:string;target_name:string|null;target:unknown}[];
  facts:{time:number;name:string;stage_label:string;age:number;needs:Record<string,number>;traits:Record<string,number>;
    goal:string;interest:string;job_label:string;money:number;food:number;meals:number;position:number[];
    memories:{id:string;time:number;text:string;summary:string;knowledge:string;source?:string}[]};
  model_result:{candidate_ids?:string[];probabilities?:number[];logits?:number[];seconds?:number;queue_seconds?:number;round_trip_seconds?:number;provider?:string}|null;
  error?:string|null;execution:Record<string,unknown>;transitions:{time:number;status:string;reason:string}[];
}
export interface DecisionPage {actor:string;records:DecisionRecord[];next_before:number|null;revision:number;scope:string;}
export interface FamilyCard {id:string;name:string;missing?:boolean;sex?:string;stage?:Stage;alive?:boolean;presence?:string;appearance?:number;}
export interface FamilyGroup<T=FamilyCard> {items:T[];total:number;page:number;pages:number;}
export interface PersonProfile {
  world:string;branch:string;
  person:FamilyCard & {age:number;birth_time:number;death_time:number|null;skills:Person['skills'];education:Person['education'];career:Pick<Person['career'],'job'|'level'|'hours'|'retired'>;goals:{text:string;completed:boolean}[]};
  parents:FamilyCard[];children:FamilyGroup;guardians:FamilyCard[];wards:FamilyGroup;care:'outside'|'community'|null;
  partners:FamilyGroup<{id:string;kind:'current'|'death'|'separated'|'recorded';ended:number|null;person:FamilyCard}>;
  history:{items:Person['milestones'];total:number;before:number|null;next_before:number|null;has_newer:boolean;previous_before:number|null};
}
export interface Snapshot {
  id:string;time:number;day:number;mode:'role'|'manage';speed:number;paused:boolean;focused:boolean;weather:string;has_game:boolean;
  people:Person[];objects:Prop[];buildings:Building[];households:Household[];events:Event[];
  current_household:string;
  thoughts:ThoughtPreview[];decision_revision:number;decision_branch:string;
  recording?:boolean;
  notices:{id:string;text:string;kind:string}[];needs:Record<string,string>;skills:Record<string,string>;
  catalog:Record<string,{name:string;price:number;w:number;d:number;action:string}>;
  config:{life_scale:number;resident_cap:number;visitor_cap:number};town:{[key:string]:any;births:number;deaths:number;immigrations:number;emigrations:number};
  model:{loaded:boolean;error:string|null;calls:number;pending:number;provider:string;device:string};
  memory?:{protected:boolean;ceiling_bytes:number;private_bytes:number;working_set_bytes:number;peak_private_bytes:number;peak_working_set_bytes:number;reason:string|null};
  storage?:{error:string|null;pending_decisions:number;pending_bytes:number};
  stats:{eligible:number;model:number;fallback:number;stale:number;errors:number;seconds:number[];steps:number};
  archive:{id:string;name:string;alive:boolean;stage:Stage;age:number;presence:string;parents:string[];children:string[];partner:string|null}[];
  traces?:{id:string;time:number;actor:string;scope:string;nodes:string[];reason:string;source?:string;chosen?:string;candidates?:string[];memories?:string[];result?:unknown}[];
}
export interface Connection {url:string;token:string;dataDir:string;}
declare global {
  interface Window {jevDesktop?:{connection:()=>Promise<Connection>;fullscreen:()=>Promise<boolean>;showData:()=>Promise<string>;quit:()=>Promise<void>};
    __JEV_QA__?:{state:()=>Snapshot|null;metrics:()=>unknown;command:(c:Record<string,unknown>)=>Promise<unknown>};}
}
