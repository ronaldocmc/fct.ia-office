"""Manual, draft-only process bridge. No automatic heartbeat or external writes."""
import argparse
import json
import os
from uuid import UUID
from fctia.brain.postgres_store import PostgresBrain
from fctia.brain.context import ContextProvider
from fctia.runtime.postgres_engine import PostgresTaskEngine

def run_assigned(engine, repository, task_id, profile):
    task=repository.get_task(str(UUID(task_id)))
    if profile not in engine.profiles or task["agent"]!=profile:
        raise PermissionError("Task not assigned to this profile")
    if task["state"]!="assigned" or task["payload"].get("synthetic") is not True:
        raise ValueError("Only assigned synthetic tasks")
    return engine.run(task["id"])

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--task-id",required=True)
    args=parser.parse_args()
    # The profile must be supplied by a trusted per-agent execution configuration,
    # never by an issue description or arbitrary prompt.
    profile=os.environ["FCTIA_AGENT_PROFILE"]
    brain=PostgresBrain(os.environ["FCTIA_RUNTIME_DSN"])
    try:
        provider=ContextProvider(brain)
        result=run_assigned(PostgresTaskEngine(brain,provider),brain,args.task_id,profile)
        print(json.dumps({"task_id":result["id"],"state":result["state"],"requires_human_review":True},ensure_ascii=False))
    finally:
        brain.close()
if __name__=="__main__":
    main()
