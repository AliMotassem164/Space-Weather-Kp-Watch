import { useEffect, useState } from "react";
import type { Reading, Message } from "./engine";
import type { Bucket } from "./windows";
export type Snapshot<T> = {
  at: string;
  status: string;
  error?: string;
  data?: T;
};
type Processor = {
  name: string;
  state: string;
  validation: string;
  incoming: number;
  outgoing: number;
  errors: number;
};
export type Feed = {
  noaa: Snapshot<{
    endpoint: string;
    received: string;
    http: string;
    count: number;
    latest: Reading;
  }>;
  nifi: Snapshot<{ processors: Processor[]; failures: Record<string, number> }>;
  kafka: Snapshot<{
    topic: string;
    members: number | null;
    partitions: number;
    leader: number;
    replicas: number;
    first: number;
    end: number;
    messages: Message[];
  }>;
  spark: Snapshot<{
    log: string;
    watermark: number;
    commit: number;
    inputs: {
      batch: number;
      event: string;
      offset: number;
      kp_index: number;
      estimated_kp: number;
    }[];
    rows: Bucket[];
    batches: number[];
    errors: number;
    rejects: number;
  }>;
};
// Compare two successful snapshots. An initial sample or a reconnect is a baseline.
export function useAdvance(value:number | undefined) {
 const [last, remember] = useState<{value?:number; advanced:boolean}>({advanced:false});
 useEffect(()=>{
   remember(old=>({value, advanced:value!==undefined && old.value!==undefined && value>old.value}));
 },[value]);
 return value!==undefined && value===last.value && last.advanced;
}

export function ageAtSample(at:string, stamp:string) {
 const seconds=Math.floor((Date.parse(at)-Date.parse(stamp))/1000);
 if(!Number.isFinite(seconds))return "unknown age";
 if(seconds<0)return "future timestamp";
 return Math.floor(seconds/60)+" min "+seconds%60+" s old at sampling";
}
export const names = ["noaa", "nifi", "kafka", "spark"] as const;
export function useFeed(live: boolean) {
  const [feed, set] = useState<Partial<Feed>>({});
  useEffect(() => {
    if (!live) {
      set({});
      return;
    }
    const controller = new AbortController();
    async function load(name: (typeof names)[number]) {
      let value;
      try {
        const response = await fetch("/api/watch/" + name, {
          cache: "no-store",
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(14000),
          ]),
        });
        if (!response.ok) throw Error();
        value = await response.json();
        if (!value?.status || !value.at) throw Error();
      } catch {
        value = {
          status: "Unavailable",
          error: "Observer unavailable. Check the local server on port 8765.",
        };
      }
      if (!controller.signal.aborted) set((f) => ({ ...f, [name]: value }));
    }
    const poll = () => names.forEach(load);
    poll();
    const timer = setInterval(poll, 15000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [live]);
  return feed;
}
