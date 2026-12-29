from app.agents.safety_agent import run_safety_agent

result = run_safety_agent(1204782)

print("\nSAFETY AGENT RESULT")
print("===================")

for key, value in result.items():
    print(f"{key}: {value}")