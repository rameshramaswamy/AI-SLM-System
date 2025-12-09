import os
import torch
from trl import SFTTrainer
from transformers import TrainingArguments
from unsloth import FastLanguageModel
from datasets import Dataset

class LoRAFactory:
    def __init__(self, config):
        self.config = config
        self.max_seq_length = config['training']['max_seq_length']
        self.dtype = None # Auto detection
        self.load_in_4bit = config['training']['load_in_4bit']

    def load_base_model(self):
        """Loads the quantized base model efficiently."""
        print(f"Loading Base Model: {self.config['project']['base_model']}...")
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=self.config['project']['base_model'],
            max_seq_length=self.max_seq_length,
            dtype=self.dtype,
            load_in_4bit=self.load_in_4bit,
        )
        return model, tokenizer

    def train_adapter(self, domain: str, data: list):
        """Fine-tunes the model for a specific domain and saves the adapter."""
        print(f"\n🚀 Starting Training for Domain: {domain.upper()}")
        
        model, tokenizer = self.load_base_model()

        # Add LoRA adapters
        model = FastLanguageModel.get_peft_model(
            model,
            r=self.config['training']['r'],
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                            "gate_proj", "up_proj", "down_proj",],
            lora_alpha=self.config['training']['lora_alpha'],
            lora_dropout=self.config['training']['lora_dropout'],
            bias=self.config['training']['bias'],
            use_gradient_checkpointing="unsloth",
        )

       
        formatted_data = []
        for entry in data:
            # OPTIMIZATION 3: Standardize on Chat Message Format (OpenAI style)
            # This allows the tokenizer to apply the correct <|begin_of_text|>, <|start_header_id|>, etc.
            messages = [
                {"role": "system", "content": f"You are an expert AI assistant specialized in {domain}."},
                {"role": "user", "content": f"{entry['instruction']}\n\nContext:\n{entry['input']}"},
                {"role": "assistant", "content": entry['output']}
            ]
            
            # Use the tokenizer's internal template
            text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=False
            )
            formatted_data.append({"text": text})

        dataset = Dataset.from_list(formatted_data)

        # Config output directory
        output_dir = os.path.join(self.config['paths']['adapters'], f"{domain}_lora")

        trainer = SFTTrainer(
            model=model,
            tokenizer=tokenizer,
            train_dataset=dataset,
            dataset_text_field="text",
            max_seq_length=self.max_seq_length,
            packing=True, 
            args=TrainingArguments(
                per_device_train_batch_size=self.config['training']['batch_size'],
                gradient_accumulation_steps=self.config['training']['gradient_accumulation_steps'],
                warmup_steps=5,
                max_steps=self.config['training']['max_steps'],
                learning_rate=float(self.config['training']['learning_rate']),
                fp16 = (self.config['hardware']['precision'] == "fp16"),
                bf16 = (self.config['hardware']['precision'] == "bf16"),
                dataloader_num_workers = self.config['training'].get('dataset_num_proc', 2),
                group_by_length=True, 
                logging_steps=1,
                output_dir=output_dir,
                optim="adamw_8bit",
                neftune_noise_alpha=5, 
            ),
        )

        trainer.train()
        
        # Save only the LoRA adapter
        print(f"💾 Saving Adapter to {output_dir}")
        model.save_pretrained(output_dir)
        tokenizer.save_pretrained(output_dir)
        
        # Clean up Memory
        del model
        del tokenizer
        torch.cuda.empty_cache()