from app.services.prescription_service import get_prescription_policy

result = get_prescription_policy(1204782)

print("\nPRESCRIPTION POLICY RESULT")
print("=========================")

for key, value in result.items():
    print(f"{key}: {value}")