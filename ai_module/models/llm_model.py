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
    QA_DOMAIN_TEMPLATE,
    DATA_ANALYSIS_INSTRUCTIONS,
    GRAPH_ANALYSIS_SYSTEM_PROMPT
)
from ..prompts.domain_knowledge import (
    SOLVER_DECISION_LOGIC,
    ALARM_DEFINITIONS,
    OUTCOME_INDICATORS,
    COMPONENT_RELATIONSHIPS,
    REAL_WORLD_STAKES,
    NAVIGATION_GUIDE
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
    async def _call_openai(self, system_prompt: str, user_prompt: str, tools: List[Dict] = None) -> Any:
        """
        Helper to call OpenAI with retry logic. 
        Returns full response object if tools present, or string content if not.
        """
        if not self.client:
            return "[MOCK] Real AI response requires OPENAI_API_KEY."
        
        try:
            kwargs = {
                "model": "gpt-4o",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.2
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"

            return await self.client.chat.completions.create(**kwargs)
        except Exception as e:
            print(f"CRITICAL LLM ERROR: {str(e)}") # <--- Debug Log
            raise e

    async def generate_answer(self, question: str, context: Dict[str, Any], user_id: str = None) -> Dict[str, str]:
        """
        Answer utilizing domain knowledge and DATABASE TOOLS with SECURITY.
        """
        # ... (Persona logic) ...
        persona = PERSONA_ENGINEER
        if "risk" in question.lower() or "financial" in question.lower() or "business" in question.lower():
             persona = PERSONA_EXECUTIVE

        # Serialize Context
        retrieved_data = context.get("retrieved_info", []) if isinstance(context, dict) else context
        user_context_data = context.get("user_context", {}) if isinstance(context, dict) else {}
        
        # Extract Current Page for High Visibility
        current_page = "Unknown Page"
        if isinstance(user_context_data, dict):
            current_page = user_context_data.get("page", "Unknown Page")
            
        context_str = json.dumps(retrieved_data, indent=2)
        user_context_str = json.dumps(user_context_data, indent=2)
        
        user_prompt = QA_DOMAIN_TEMPLATE.format(
            persona=persona,
            solver_logic=SOLVER_DECISION_LOGIC,
            component_relationships=COMPONENT_RELATIONSHIPS,
            real_world_stakes=REAL_WORLD_STAKES,
            navigation_guide=NAVIGATION_GUIDE,
            current_page=current_page,
            user_id=user_id if user_id else "Unknown User", # <--- NEW: Identify User
            context=context_str,
            user_context=user_context_str,
            data_analysis_instructions=DATA_ANALYSIS_INSTRUCTIONS,
            question=question
        )
        
        system_prompt = (
            "You are an Active Database Researcher & AI Assistant. "
            "Your Primary Source of Truth is the DATABASE, not the screen. "
            "If the user asks about Scenarios, Graphs, or Production, you MUST use the `query_database` tool to fetch the real data. "
            "Do not be lazy. Search for the data. "
            "When answering, provide DEEP ENGINEERING ANALYSIS. Identify outliers, correlations, and risks. "
            "Do NOT simply output the raw data rows."
        )

        # Define Tool
        db_tool = {
            "type": "function",
            "function": {
                "name": "query_database",
                "description": "Query the AI Context Database with sorting and filtering.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_name": {"type": "string", "description": "The entity key (e.g. 'scenarios', 'gcps'). Do NOT add 'ai_' prefix."},
                        "filter_json": {"type": "string", "description": "JSON string for filtering metadata (e.g. '{\"npv\": 500}')."},
                        "sort_by": {"type": "string", "description": "Field name to sort by (e.g. 'npv', 'date')."},
                        "order": {"type": "string", "enum": ["ASC", "DESC"], "default": "DESC"},
                        "limit": {"type": "integer", "default": 5}
                    },
                    "required": ["table_name"]
                }
            }
        }

        # 1. First Call
        response = await self._call_openai(system_prompt, user_prompt, tools=[db_tool])
        
        msg = response.choices[0].message
        
        # 2. Check for Tool Call
            # 2. Check for Tool Call
        if msg.tool_calls:
            # We need to execute the tool
            try:
                from ..services.context import ContextManager
                ctx = ContextManager()
                
                tool_outputs = []
                for tool_call in msg.tool_calls:
                    if tool_call.function.name == "query_database":
                        args = json.loads(tool_call.function.arguments)
                        
                        try:
                            # Execute
                            # Parse filter_json back to dict if string
                            f_json = args.get("filter_json")
                            if isinstance(f_json, str):
                                try:
                                    f_json = json.loads(f_json)
                                except:
                                    f_json = None
                                    
                            results = await ctx.embeddings.structured_query(
                                table_name=args["table_name"],
                                filter_json=f_json,
                                sort_by=args.get("sort_by"),
                                order=args.get("order", "DESC"),
                                limit=args.get("limit", 5),
                                user_id=user_id # <--- PASS SECURITY CONTEXT
                            )
                            content_str = json.dumps(results)
                        except Exception as tool_e:
                            print(f"[Tool Execution Error] {str(tool_e)}")
                            content_str = f"Error executing query_database: {str(tool_e)}"

                        tool_outputs.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": "query_database",
                            "content": content_str
                        })
            except Exception as e:
                print(f"[Tool Handler FATAL] {str(e)}")
                # Fail gracefully if import/context fails
                tool_outputs = [{
                    "tool_call_id": msg.tool_calls[0].id,
                    "role": "tool",
                    "name": "query_database",
                    "content": f"Critical System Error: {str(e)}"
                }]
            
            # 3. Second Call (Feed back results)
            # Re-construct messages list
            # Re-construct messages list
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
                msg, # The assistant's tool request
                *tool_outputs # The results
            ]
            
            # Force final answer (no tools this time, or allow recursion? standard is 1 hop usually enough)
            final_resp = await self.client.chat.completions.create(
                model="gpt-4o",
                messages=messages,
                temperature=0.2
            )
            return {"answer": final_resp.choices[0].message.content}

        # If no tool called, return content
        content = msg.content
        if not content:
            content = "I'm sorry, I couldn't process that request."
            
        return {"answer": content}

    def _downsample_data(self, data: List[Dict[str, Any]], max_points: int = 300) -> List[Dict[str, Any]]:
        """
        Smart Downsampling (Min-Max Bucketing).
        Instead of slicing, we divide into buckets and pick Min and Max from each.
        This preserves outliers (spikes/drops) which are critical for engineering analysis.
        """
        if not data or len(data) <= max_points:
            return data

        # If data is not numerical (e.g. list of strings), fall back to slicing
        if not all(isinstance(x, dict) and "value" in x for x in data):
             step = len(data) // max_points
             return data[::step][:max_points]

        # Smart Bucketing
        # We want `max_points` total. So we need `max_points / 2` buckets (since we take min & max).
        num_buckets = max(1, max_points // 2)
        bucket_size = len(data) / num_buckets
        
        downsampled = []
        
        for i in range(num_buckets):
            start_idx = int(i * bucket_size)
            end_idx = int((i + 1) * bucket_size)
            bucket = data[start_idx:end_idx]
            
            if not bucket:
                continue
                
            # Find Min and Max entries in this bucket based on 'value'
            # We assume 'value' is the key metric.
            try:
                min_item = min(bucket, key=lambda x: float(x.get("value", 0)))
                max_item = max(bucket, key=lambda x: float(x.get("value", 0)))
                
                # Append both (sort by date/index later if needed, but usually just appending order works for trends)
                # To keep time order, we check their relative positions
                if bucket.index(min_item) < bucket.index(max_item):
                    downsampled.append(min_item)
                    if min_item != max_item:
                        downsampled.append(max_item)
                else:
                    downsampled.append(max_item)
                    if min_item != max_item:
                        downsampled.append(min_item)
            except Exception:
                # Fallback if values are strings or garbage
                downsampled.append(bucket[0])

        return downsampled

    def _to_csv_string(self, data: List[Dict[str, Any]]) -> str:
        """
        Convert list of dicts to a clean CSV string for the AI.
        Format: Row, Date, Value
        """
        if not data:
            return ""
            
        csv_lines = ["Row_ID, Date, Value"]
        for idx, item in enumerate(data):
            # Extract date/time
            date_val = item.get("date") or item.get("week") or item.get("time") or f"T{idx}"
            
            # Extract value
            val = item.get("value")
            if val is None:
                # Try to find first numerical value if 'value' key missing
                for k, v in item.items():
                    if isinstance(v, (int, float)):
                        val = v
                        break
            
            # Formatting
            if isinstance(val, float):
                val = f"{val:.2f}"
            
            csv_lines.append(f"{idx+1}, {date_val}, {val}")
            
        return "\n".join(csv_lines)

    def _render_graph_to_image(self, data: List[Dict[str, Any]], title: str, x_label: str, y_label: str) -> str:
        """
        Ghost Renderer: Draws the graph in memory using matplotlib and returns Base64 image.
        """
        try:
            import matplotlib.pyplot as plt
            import io
            import base64
            
            # Setup data
            dates = [str(x.get("date") or x.get("year") or i) for i, x in enumerate(data)]
            
            # Robust Value Extraction (Handle missing "value" key)
            values = []
            for item in data:
                val = item.get("value")
                if val is None:
                    # Search for first number
                    for k, v in item.items():
                        if isinstance(v, (int, float)) and not isinstance(v, bool): 
                            val = v
                            break
                values.append(float(val) if val is not None else 0.0)
            
            # Use Index if dates are just years and repetitive
            x_points = range(len(values))
            
            plt.figure(figsize=(10, 6))
            plt.plot(x_points, values, marker='o', linestyle='-', color='b')
            plt.title(title)
            plt.xlabel(x_label)
            plt.ylabel(y_label)
            plt.grid(True)
            
            # Save to buffer
            buf = io.BytesIO()
            plt.savefig(buf, format='png')
            buf.seek(0)
            img_str = base64.b64encode(buf.read()).decode('utf-8')
            plt.close()
            
            return img_str
        except Exception as e:
            print(f"Ghost Render Error: {e}")
            return ""

    async def analyze_graph(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stateless Graph Analysis using Vision (Ghost Rendering).
        Input: Raw JSON data + Metadata
        Output: Structured Analysis JSON
        """
        if not self.client:
            return {"error": "Mock Mode - No API Key"}

        # --- STEP 1: PRE-FLIGHT CHECK ---
        raw_data = request_data.get("data", [])
        if not raw_data or not isinstance(raw_data, list) or len(raw_data) == 0:
            return {
                "summary": "No data points provided.",
                "key_insights": [],
                "trend_direction": "stable"
            }
            
        # --- CORRECTION LOGIC (Keep the Cumulative Fix) ---
        g_ctx = request_data.get("graph_context", {})
        graph_desc = g_ctx.get("graph_description", "Unknown Graph")
        print(f"DEBUG: STARTING ANALYSIS FOR GRAPH: '{graph_desc}'")
        
        y_label = g_ctx.get("y_axis_label", "Value")
        if "rate" in y_label.lower() or "mmscfd" in y_label.lower() or "bpd" in y_label.lower():
             # Check if Strictly/Mostly Increasing
             try:
                 values = [float(x.get("value", 0)) for x in raw_data if isinstance(x.get("value"), (int, float))]
                 if len(values) > 10:
                     # Robust Heuristic: >85% steps are increasing
                     increases = 0
                     for i in range(len(values)-1):
                         if values[i+1] >= values[i]:
                             increases += 1
                     
                     percent_increasing = increases / (len(values)-1)
                     is_mostly_increasing = percent_increasing > 0.85
                     is_end_max = values[-1] >= max(values) * 0.95
                     
                     print(f"DEBUG: Y-Label='{y_label}' | Increasing={percent_increasing:.1%} | EndMax={is_end_max}")
                     print(f"DEBUG: Values Sample: {values[:5]} ... {values[-5:]}")

                     if is_mostly_increasing and is_end_max:
                         print(f"GRAPH V3: Detected CUMULATIVE data ({percent_increasing:.1%} increasing). Auto-Deriving Rate.")
                         raw_data = self._derive_rate_from_cumulative(raw_data)
                     else:
                         print("GRAPH V3: Correction Skipped (Data does not look Cumulative enough)")
             except Exception as e:
                 print(f"Correction Logic Error: {e}")

        # --- STEP 2: GHOST RENDER (VISION STRATEGY) ---
        from ..prompts.templates import GRAPH_ANALYSIS_VISION_SYSTEM_PROMPT
        
        graph_desc = g_ctx.get("graph_description", "Production Data")
        x_label = g_ctx.get("x_axis_label", "Date")
        
        # Render
        base64_image = self._render_graph_to_image(raw_data, graph_desc, x_label, y_label)
        
        if base64_image:
            print("GRAPH V3: Vision Strategy Active. Sending Image.")
            user_msg = request_data.get("message", "Analyze the trends.")
            
            messages = [
                {"role": "system", "content": GRAPH_ANALYSIS_VISION_SYSTEM_PROMPT},
                {"role": "user", "content": [
                    {"type": "text", "text": f"Context: {graph_desc}\nUser Question: {user_msg}"},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}}
                ]}
            ]
            
            try:
                response = await self.client.chat.completions.create(
                    model="gpt-4o", # Vision enabled
                    messages=messages,
                    temperature=0.2,
                    response_format={"type": "json_object"}
                )
                return json.loads(response.choices[0].message.content)
            except Exception as e:
                print(f"Vision API Error: {e}")
                # Fallback to CSV strategy below if needed, but for now we trust Vision.
                raise e
        
        # Fallback to CSV if render fails
        return {"error": "Rendering failed"}
