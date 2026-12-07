from pathlib import Path

from agent_trace_explorer.demo import write_demo_reports

# Same reports as `trace-explorer demo`, written next to this script (git-ignored).
write_demo_reports(Path(__file__).parent)
print("wrote demo HTML")
