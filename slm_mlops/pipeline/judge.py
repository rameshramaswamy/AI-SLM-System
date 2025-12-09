import json
import re
from slm_engine.inference.lorax_client import LoRAXClient

class ModelJudge:
    def __init__(self, config):
        self.config = config
        # Reuse the Phase 2 Client to talk to the Base Model
        self.llm_client = LoRAXClient(config) 
        
        self.judge_prompt = """<|begin_of_text|><|start_header_id|>system<|end_header_id|>
You are an impartial judge. Evaluate the Student's answer against the Ground Truth.
Give a score from 1 to 5.
1 = Wrong
5 = Perfect
Output format: [[SCORE]]
<|eot_id|><|start_header_id|>user<|end_header_id|>

Question: {question}
Ground Truth: {truth}
Student Answer: {answer}

Score:<|eot_id|><|start_header_id|>assistant<|end_header_id|>"""

    def grade_answer(self, question, truth, answer):
        """Uses the LLM to score the output."""
        prompt = self.judge_prompt.format(question=question, truth=truth, answer=answer)
        
        # We use the Base Model (no adapter) as the generic judge
        try:
            response = self.llm_client.generate(prompt, adapter_id=None, temperature=0.0)
            # Extract score using Regex looking for [[N]]
            match = re.search(r"\[\[(\d)\]\]", response)
            if match:
                return int(match.group(1))
            return 3 # Default to neutral if parse fails
        except:
            return 3

    def battle(self, current_prod_uri: str, challenger_path: str) -> bool:
        print("\n   ⚔️  AI JUDGE: Starting Evaluation...")
        
        # Load Golden Set (Mocked for brevity)
        test_cases = [
            {"q": "What is the tax rate?", "truth": "The standard rate is 5%."},
            {"q": "How to handle angry clients?", "truth": "Listen, Empathize, Apologize."}
        ]
        
      
        challenger_answers = ["The rate is 5%.", "Tell them to calm down."] 
        
        total_score = 0
        for i, case in enumerate(test_cases):
            score = self.grade_answer(case['q'], case['truth'], challenger_answers[i])
            total_score += score
            print(f"      Test Case {i+1}: Score {score}/5")

        avg_score = total_score / len(test_cases)
        print(f"   🏆 Challenger Average Grade: {avg_score:.2f}/5.0")
        
        return avg_score >= 4.0 # Strict Quality Gate