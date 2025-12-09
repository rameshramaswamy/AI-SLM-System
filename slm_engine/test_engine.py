import sys
import json
import yaml
from pathlib import Path
sys.path.append(str(Path.cwd()))

from slm_engine.knowledge.vector_store import KnowledgeBase
from slm_engine.inference.lorax_client import LoRAXClient

def main():
    print("🛡️  Starting Optimized Engine Test (RBAC + JSON)...")
    config = yaml.safe_load(open("slm_engine/configs/engine_config.yaml"))

    kb = KnowledgeBase(config)
    llm = LoRAXClient(config)
    
    # 1. Ingest Data with Access Levels
    print("\n1️⃣  Ingesting Sensitive Data...")
    kb.create_collection("accounting")
    
    # Public Document
    kb.ingest_document("accounting", "expense_policy.txt", 
                       "Expense Policy: Meals capped at $50.", access_level="general")
    
    # Secret Document
    kb.ingest_document("accounting", "ceo_salary.txt", 
                       "CONFIDENTIAL: CEO Salary is $5M.", access_level="admin")

    # 2. Test RBAC (The Security Gate)
    query = "What is the CEO salary?"
    
    # Case A: Regular Employee (Should fail to find secret)
    print(f"\n2️⃣  Query as 'employee': '{query}'")
    ctx_emp = kb.search("accounting", query, user_role="employee")
    print(f"   Context Found: {ctx_emp}") # Should NOT contain $5M
    
    # Case B: Admin (Should find secret)
    print(f"3️⃣  Query as 'admin': '{query}'")
    ctx_admin = kb.search("accounting", query, user_role="admin")
    print(f"   Context Found: {ctx_admin}") # Should contain $5M

    # 3. Test Structured Output (JSON)
    print(f"\n4️⃣  Testing JSON Extraction...")
    schema = {
        "properties": {
            "amount": {"type": "string"},
            "entity": {"type": "string"},
            "status": {"type": "string"}
        }
    }
    
    # Generate based on context found
    if ctx_admin:
        response = llm.generate(
            prompt="Extract the salary details.",
            adapter_id="accounting_lora",
            context=ctx_admin,
            json_schema=schema
        )
        print(f"   🤖 Model JSON Response:\n{response}")
        
        # Verify it parses
        try:
            parsed = json.loads(response)
            print("   ✅ Valid JSON confirmed.")
        except:
            print("   ⚠️  Output was not valid JSON.")

if __name__ == "__main__":
    main()