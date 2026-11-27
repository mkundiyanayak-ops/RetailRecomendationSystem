import json
import os
import sys

def inspect_raw_records():
    print("--- First 3 records from meta_Amazon_Fashion.jsonl ---")
    with open("data/meta_Amazon_Fashion.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if i >= 3:
                break
            record = json.loads(line.strip())
            print(f"Record {i}:")
            for k, v in record.items():
                if isinstance(v, (list, dict)) and len(str(v)) > 100:
                    print(f"  {k}: {type(v)} (len={len(v)}) -> {str(v)[:100]}...")
                else:
                    print(f"  {k}: {v}")

    print("\n--- First 3 records from Amazon_Fashion.jsonl ---")
    with open("data/Amazon_Fashion.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if i >= 3:
                break
            record = json.loads(line.strip())
            print(f"Record {i}:")
            for k, v in record.items():
                if isinstance(v, (list, dict)) and len(str(v)) > 100:
                    print(f"  {k}: {type(v)} (len={len(v)}) -> {str(v)[:100]}...")
                else:
                    print(f"  {k}: {v}")

if __name__ == "__main__":
    inspect_raw_records()
