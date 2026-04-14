import json

with open('data/agents.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f"Performers: {len(data['performers'])}")
print(f"Critics: {len(data['critics'])}")
print(f"Audience: {len(data['audience'])}")
print(f"Total: {len(data['performers']) + len(data['critics']) + len(data['audience']) + 1}")

print("\nAudience list:")
for i, a in enumerate(data['audience'], 1):
    print(f"{i}. {a['name']}")

