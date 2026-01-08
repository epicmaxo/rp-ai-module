import os
import json
import tiktoken
from typing import Dict, Any, List, Optional
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from dotenv import load_dotenv
from ..prompts.templates import (
    PERSONA_ENGINEER, 
    PERSONA_DATA_SCIENTIST, 
    PERSONA_EXECUTIVE,
    COT_SOLVER_SUMMARY_TEMPLATE,
    COT_GRAPH_EXPLANATION_TEMPLATE,
    QA_DOMAIN_TEMPLATE,
    DATA_ANALYSIS_INSTRUCTIONS
)
from ..prompts.domain_knowledge import (
    SOLVER_DECISION_LOGIC,
    ALARM_DEFINITIONS,
    OUTCOME_INDICATORS,
    COMPONENT_RELATIONSHIPS,
    REAL_WORLD_STAKES
)

# Load environment variables
load_dotenv()

class LLMService:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = None
        self.encoder = tiktoken.get_encoding("cl100k_base")
        
        if self.api_key and "sk-" in self.api_key:
             self.client = AsyncOpenAI(api_key=self.api_key)
        else:
            print("WARNING: No valid OPENAI_API_KEY found. LLMService will default to mock mode.")

    def count_tokens(self, text: str) -> int:
        """Count tokens to prevent overflow."""
        return len(self.encoder.encode(text))

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(Exception)
    )
    async def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        """Helper to call OpenAI with retry logic."""
        if not self.client:
            return "[MOCK] Real AI response requires OPENAI_API_KEY. (Robust System Active)"
        
        # Check token limits (simple check, assuming 128k context)
        total_tokens = self.count_tokens(system_prompt + user_prompt)
        if total_tokens > 120000:
             raise ValueError(f"Token limit exceeded: {total_tokens} tokens.")

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.2 # Lower temperature for analytical tasks
            )
            return response.choices[0].message.content
        except Exception as e:
            # Re-raise for tenacity to catch
            raise e

    async def generate_answer(self, question: str, context: Dict[str, Any]) -> Dict[str, str]:
        """
        Answer utilizing domain knowledge with the appropriate persona.
        """
        # Determine persona based on question content
        persona = PERSONA_ENGINEER
        if "risk" in question.lower() or "financial" in question.lower() or "business" in question.lower():
             persona = PERSONA_EXECUTIVE

        # Extract parts for clearer prompting
        retrieved_data = context.get("retrieved_info", []) if isinstance(context, dict) else context
        user_context_data = context.get("user_context", "Unknown") if isinstance(context, dict) else "None"

        # Serialize
        context_str = json.dumps(retrieved_data, indent=2)
        user_context_str = json.dumps(user_context_data, indent=2)
        
        user_prompt = QA_DOMAIN_TEMPLATE.format(
            persona=persona,
            solver_logic=SOLVER_DECISION_LOGIC,
            component_relationships=COMPONENT_RELATIONSHIPS,
            real_world_stakes=REAL_WORLD_STAKES,
            context=context_str,
            user_context=user_context_str,
            data_analysis_instructions=DATA_ANALYSIS_INSTRUCTIONS,
            question=question
        )
        
        system_prompt = "You are an expert AI assistant for the RPTool reservoir planning system."
        
        answer = await self._call_openai(system_prompt, user_prompt)
        return {"answer": answer}

    async def summarize(self, solver_output: Dict[str, Any]) -> Dict[str, str]:
        """Summarize solver results with alarm detection and domain knowledge."""
        context_str = json.dumps(solver_output, indent=2)
        
        scenario = solver_output.get("scenario", "Unknown")
        
        user_prompt = COT_SOLVER_SUMMARY_TEMPLATE.format(
            persona=PERSONA_ENGINEER,  # Engineer persona for technical analysis
            scenario=scenario,
            alarm_definitions=ALARM_DEFINITIONS,
            outcome_indicators=OUTCOME_INDICATORS,
            context=context_str
        )
        
        system_prompt = "You are analyzing reservoir simulation results with focus on alarms and contract compliance."
        
        summary = await self._call_openai(system_prompt, user_prompt)
        return {"summary": summary}

    async def explain_graph(self, graph_data: Dict[str, Any]) -> Dict[str, str]:
        """Explain graph trends using domain knowledge of production patterns."""
        title = graph_data.get("title", "Untitled")
        graph_type = graph_data.get("type", "chart")
        data_sample = json.dumps(graph_data.get("data", [])[:10], indent=2)  # First 10 points
        annotations = json.dumps(graph_data.get("annotations", []), indent=2)
        
        user_prompt = COT_GRAPH_EXPLANATION_TEMPLATE.format(
            persona=PERSONA_ENGINEER,
            title=title,
            graph_type=graph_type,
            component_relationships=COMPONENT_RELATIONSHIPS,
            outcome_indicators=OUTCOME_INDICATORS,
            data_sample=data_sample,
            annotations=annotations
        )
        
        system_prompt = "You are explaining production graphs with understanding of GCP relationships and plateau quality."
        
        explanation = await self._call_openai(system_prompt, user_prompt)
        return {"explanation": explanation}
