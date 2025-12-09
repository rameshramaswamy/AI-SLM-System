import os
from jinja2 import Environment, FileSystemLoader

class PromptManager:
    def __init__(self, template_dir="slm_engine/prompts/templates"):
        # Create dir if not exists (for scaffolding)
        os.makedirs(template_dir, exist_ok=True)
        self.env = Environment(loader=FileSystemLoader(template_dir))

    def render(self, template_name: str, **kwargs) -> str:
        """Renders a Jinja2 template with provided context."""
        template = self.env.get_template(template_name)
        return template.render(**kwargs)