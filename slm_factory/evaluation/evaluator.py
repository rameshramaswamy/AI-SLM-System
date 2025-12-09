from ctypes import util
import torch
from unsloth import FastLanguageModel

class ModelEvaluator:
    def __init__(self, config):
        self.config = config

    def evaluate(self, domain: str, test_queries: list):
        """Loads a specific adapter and runs inference."""
        adapter_path = f"{self.config['paths']['adapters']}/{domain}_lora"
        
        print(f"\n🔍 Evaluating Domain: {domain} using adapter: {adapter_path}")
        
        # Load Base Model + Adapter
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=adapter_path, # In Unsloth/PEFT, loading the adapter dir loads base+adapter
            max_seq_length=2048,
            load_in_4bit=True,
            dtype=None
        )
        FastLanguageModel.for_inference(model)

        alpaca_prompt = """Below is an instruction that describes a task, paired with an input that provides further context. Write a response that appropriately completes the request.

### Instruction:
{}

### Input:
{}

### Response:
"""

        results = {}
        for query in test_queries:
            inputs = tokenizer(
                [alpaca_prompt.format(query["instruction"], query["input"])], 
                return_tensors="pt"
            ).to("cuda")

            outputs = model.generate(**inputs, max_new_tokens=64, use_cache=True)
            generated_text = tokenizer.batch_decode(outputs, skip_special_tokens=True)[0]
            answer = generated_text.split("### Response:")[-1].strip()

            # SCORING LOGIC
            # If we have an expected output (Ground Truth), we score against it.
            score = 0.0
            if "expected_output" in query:
                emb1 = self.judge_model.encode(answer, convert_to_tensor=True)
                emb2 = self.judge_model.encode(query["expected_output"], convert_to_tensor=True)
                score = util.pytorch_cos_sim(emb1, emb2).item()
                total_score += score

            results[query["instruction"]] = {
                "generated": answer,
                "score": round(score, 4)
            }

        avg_score = total_score / len(test_queries) if test_queries else 0
        print(f"   📊 Average Domain Score: {avg_score:.4f} / 1.0")

        del model
        torch.cuda.empty_cache()
        return results