"""TEST ONLY. A scripted stand-in for a language model; it is never imported by the application."""
import json
import re

from app.llm.provider import LLMError


def blocks(text):
    return {k: v for k, v in re.findall(r'<untrusted_data source="(\w+)">\n(.*?)\n</untrusted_data>', text, re.S)}


class FakeProvider:
    model = "fake-test-model"

    def __init__(self, **overrides):
        self.overrides = overrides  # agent -> callable(data) returning a dict, or raising
        self.calls = []
        self.seen = []

    def chat(self, messages, schema):
        system, user = messages[0]["content"], messages[1]["content"]
        agent = {"PlanDraft": "orchestrator", "Strategy": "strategy", "Review": "reviewer",
                 "ExecutiveSummary": "report_generator", "SecurityOpinion": "security",
                 "Narrative": "research" if "business research analyst" in system else "data_analyst"}[schema["title"]]
        self.calls.append(agent)
        self.seen.append((agent, system, user))
        data = blocks(user)
        out = self.overrides.get(agent, getattr(self, agent))(data)
        return (out if isinstance(out, str) else json.dumps(out)), 100, 20

    def security(self, d):
        return {"suspicious": False, "reason": ""}

    def orchestrator(self, d):
        files = d.get("attached_files", "")
        return {"intent": "sales_analysis", "objective": "Explain the change in sales and suggest actions",
                "period": "quarter", "needs_data": "csv" in files, "needs_documents": "txt" in files,
                "needs_research": False, "needs_strategy": True, "research_queries": []}

    def data_analyst(self, d):
        pct = json.loads(d["metrics"])["m:revenue.change_pct"][1]
        return {"summary": "Revenue changed between the two periods.",
                "findings": [{"statement": f"Revenue changed by {pct}%.", "evidence_ids": ["m:revenue.change_pct"],
                              "is_hypothesis": False}], "limitations": []}

    def research(self, d):
        return {"summary": "The document was reviewed.",
                "findings": [{"statement": "The document describes a supply problem.", "evidence_ids": ["d1"],
                              "is_hypothesis": False}], "limitations": []}

    def strategy(self, d):
        first = next(iter(json.loads(d["valid_evidence"])))
        return {"recommendations": [{"problem": "Revenue declined", "evidence_ids": [first],
                                     "solution": "Review the weakest region", "expected_impact": "Clearer causes",
                                     "difficulty": "low", "risks": "Takes staff time", "priority": "high"}]}

    def reviewer(self, d):
        return {"passed": True, "issues": []}

    def report_generator(self, d):
        return {"summary": "Revenue declined and one action is proposed.", "key_points": ["Review the weakest region"]}


def outage(data):
    raise LLMError("Model unavailable: cannot reach the model server")
