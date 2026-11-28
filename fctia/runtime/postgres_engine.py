"""PostgreSQL-backed experimental task lifecycle; no long-lived task cache."""
from copy import deepcopy
from .tasks import TaskEngine

class PostgresTaskEngine(TaskEngine):
    def __init__(self, repository, context_provider=None):
        super().__init__()
        self.repository = repository
        self.context_provider = context_provider
        self._expected = None
        self._context = []

    @property
    def tasks(self):
        return self._working_tasks

    @tasks.setter
    def tasks(self, value):
        self._working_tasks = value

    def _record(self, task, actor, action):
        self.events = []
        super()._record(task, actor, action)
        self.repository.save_task(task, self.events[-1], self._expected)
        self._expected = deepcopy(task)

    def _perform(self, method, ident, *args):
        self._working_tasks = {}
        self._expected = None
        self._context = []
        try:
            if ident is not None:
                old = self.repository.get_task(ident)
                self._expected = deepcopy(old)
                self._working_tasks[ident] = old
            return method(*args)
        finally:
            self._working_tasks = {}
            self._expected = None
            self._context = []
            self.events = []

    def create(self, title, skill, payload):
        return self._perform(super().create, None, title, skill, payload)

    def assign(self, task_id, agent):
        return self._perform(super().assign, task_id, task_id, agent)

    def run(self, task_id):
        return self._perform(self._run_contextual, task_id, task_id)

    def _run_contextual(self, task_id):
        task = self.tasks[task_id]
        if task["state"] != "assigned":
            raise ValueError("Tarefa precisa estar atribuída")
        if self.context_provider:
            self._context = self.context_provider.retrieve(task["agent"], task["title"], task["payload"])
        return super().run(task_id)

    def execute_skill(self, task):
        from .skills import execute
        return execute(task["skill"], task["payload"], context=self._context)

    def review(self, task_id, approve, reviewer, comment):
        return self._perform(super().review, task_id, task_id, approve, reviewer, comment)

    def revise(self, task_id, payload):
        return self._perform(super().revise, task_id, task_id, payload)

    def list_tasks(self):
        return self.repository.list_tasks()

    def list_events(self):
        return self.repository.list_events()
