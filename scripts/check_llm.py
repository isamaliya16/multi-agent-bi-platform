"""Run the fixed scenarios against the model in your .env. Usage (from backend/): python ../scripts/check_llm.py"""
import sys

sys.path.insert(0, ".")
from app.llm.provider import default_provider
from app.prompting.registry import file_prompts
from app.services import evaluation

provider = default_provider()
print("model:", provider.model)
for agent in evaluation.OUTPUTS:
    _, cases = evaluation.load_cases(agent)
    body = file_prompts(agent)[0][2]
    rows = []
    for case in cases:
        r = evaluation.run_case(provider, body, agent, case) | {"case_id": case["id"]}
        rows.append(r)
        print(f"  {agent:13} {case['id']:20} {'pass' if r['passed'] else 'FAIL'} {r['latency_ms']} ms",
              r["error"] or [k for k, v in r["checks"].items() if not v] or "")
    s = evaluation.summarise(rows)
    print(f"{agent}: pass rate {s['pass_rate']:.0%}, average {s['avg_latency_ms']} ms")
