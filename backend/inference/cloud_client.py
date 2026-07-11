import os
import httpx
import json
import asyncio
import random
from typing import AsyncGenerator, List, Dict, Any, Optional

class CloudClient:
    def __init__(self, 
                 fireworks_key: Optional[str] = None, 
                 openai_key: Optional[str] = None,
                 fireworks_model: Optional[str] = None,
                 openai_model: Optional[str] = None):
        self.fireworks_key = fireworks_key or os.getenv("FIREWORKS_API_KEY")
        self.openai_key = openai_key or os.getenv("OPENAI_API_KEY")
        
        # Default models
        self.fireworks_model = fireworks_model or "accounts/fireworks/models/glm-5p2"
        self.openai_model = openai_model or "gpt-4o-mini"

    def has_api_key(self) -> bool:
        return bool(self.fireworks_key or self.openai_key)

    async def chat(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        """Sends chat request to remote cloud model, or runs simulation if no key is set."""
        if self.fireworks_key:
            return await self._call_fireworks(messages, temperature, stream=False)
        elif self.openai_key:
            return await self._call_openai(messages, temperature, stream=False)
        else:
            return await self._simulate_cloud_chat(messages, stream=False)

    async def chat_stream(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> AsyncGenerator[str, None]:
        """Streams chat request from remote cloud model, or simulates streaming if no key is set."""
        if self.fireworks_key:
            async for chunk in self._call_fireworks_stream(messages, temperature):
                yield chunk
        elif self.openai_key:
            async for chunk in self._call_openai_stream(messages, temperature):
                yield chunk
        else:
            async for chunk in self._simulate_cloud_chat_stream(messages):
                yield chunk

    async def _call_fireworks(self, messages: List[Dict[str, str]], temperature: float, stream: bool) -> str:
        url = "https://api.fireworks.ai/inference/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.fireworks_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.fireworks_model,
            "messages": messages,
            "temperature": temperature,
            "stream": False
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
            except Exception as e:
                print(f"Error in Fireworks API: {e}")
                # Fallback to simulation on error
                return f"[Fireworks API Error. Falling back to Simulation] {await self._simulate_cloud_chat(messages, False)}"

    async def _call_openai(self, messages: List[Dict[str, str]], temperature: float, stream: bool) -> str:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.openai_model,
            "messages": messages,
            "temperature": temperature,
            "stream": False
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
            except Exception as e:
                print(f"Error in OpenAI API: {e}")
                return f"[OpenAI API Error. Falling back to Simulation] {await self._simulate_cloud_chat(messages, False)}"

    async def _call_fireworks_stream(self, messages: List[Dict[str, str]], temperature: float) -> AsyncGenerator[str, None]:
        url = "https://api.fireworks.ai/inference/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.fireworks_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.fireworks_model,
            "messages": messages,
            "temperature": temperature,
            "stream": True
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                async with client.stream("POST", url, headers=headers, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                chunk = data["choices"][0]["delta"].get("content", "")
                                if chunk:
                                    yield chunk
                            except Exception:
                                pass
            except Exception as e:
                print(f"Error in Fireworks streaming API: {e}")
                yield f"\n[Fireworks Stream Error: {str(e)}. Falling back to simulation...]\n"
                async for chunk in self._simulate_cloud_chat_stream(messages):
                    yield chunk

    async def _call_openai_stream(self, messages: List[Dict[str, str]], temperature: float) -> AsyncGenerator[str, None]:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.openai_model,
            "messages": messages,
            "temperature": temperature,
            "stream": True
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                async with client.stream("POST", url, headers=headers, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                chunk = data["choices"][0]["delta"].get("content", "")
                                if chunk:
                                    yield chunk
                            except Exception:
                                pass
            except Exception as e:
                print(f"Error in OpenAI streaming API: {e}")
                yield f"\n[OpenAI Stream Error: {str(e)}. Falling back to simulation...]\n"
                async for chunk in self._simulate_cloud_chat_stream(messages):
                    yield chunk

    async def _simulate_cloud_chat(self, messages: List[Dict[str, str]], stream: bool) -> str:
        prompt = messages[-1]["content"] if messages else ""
        response_text = self._generate_simulated_text(prompt)
        return response_text

    async def _simulate_cloud_chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        prompt = messages[-1]["content"] if messages else ""
        response_text = self._generate_simulated_text(prompt)
        
        # Yield the response in chunks to simulate networking latency and streaming tokens
        words = response_text.split(" ")
        for i in range(0, len(words), 3):
            chunk = " ".join(words[i:i+3]) + " "
            yield chunk
            # Simulate network pace (average 40 tokens/sec)
            await asyncio.sleep(random.uniform(0.04, 0.09))

    def _generate_simulated_text(self, prompt: str) -> str:
        prompt_lower = prompt.lower()
        
        header = "☁️ [Simulated Fireworks Llama-3-70B Cloud Model]\n\n"
        
        # Check topic to customize the response
        if "code" in prompt_lower or "write a python" in prompt_lower or "function" in prompt_lower:
            return header + (
                "Here is a high-quality, fully optimized implementation to solve your request:\n\n"
                "```python\n"
                "import time\n"
                "from typing import Generator, List\n\n"
                "def process_data_stream(data: List[dict]) -> Generator[dict, None, None]:\n"
                "    \"\"\"\n"
                "    Processes incoming batch records with high-capacity streaming pipeline.\n"
                "    Optimizes for CPU utilization and filters out duplicate records.\n"
                "    \"\"\"\n"
                "    seen_ids = set()\n"
                "    for record in data:\n"
                "        rec_id = record.get('id')\n"
                "        if rec_id and rec_id not in seen_ids:\n"
                "            seen_ids.add(rec_id)\n"
                "            # Simulate lightweight transformation\n"
                "            record['processed_at'] = time.time()\n"
                "            record['status'] = 'COMPLETED'\n"
                "            yield record\n"
                "```\n\n"
                "### Performance Metrics:\n"
                "- **Complexity Class:** High Reasoning\n"
                "- **Est. Execution Time:** ~1.2s on standard cloud hardware\n"
                "- **Memory complexity:** O(N) where N is unique entries"
            )
        elif "explain" in prompt_lower or "mechanics" in prompt_lower or "physics" in prompt_lower or "why" in prompt_lower:
            return header + (
                "Your request relates to a complex conceptual topic. Here is a structured explanation:\n\n"
                "### 1. Fundamental Principles\n"
                "At the core, the system operates on thermodynamic and probabilistic models. When a state transition occurs, "
                "the energy differential drives the system toward equilibrium. This can be modeled by the Boltzmann distribution.\n\n"
                "### 2. Secondary Interactions\n"
                "As the system scales, microscopic perturbations cascade into macroscopic properties. This is why "
                "non-linear systems display chaotic behavior, making long-term predictions highly sensitive to initial conditions.\n\n"
                "### 3. Summary & Implications\n"
                "In summary, the complexity stems from multi-body interactions that cannot be easily solved analytically, "
                "requiring numerical approximations or high-capacity neural network inference to model accurately."
            )
        elif "translate" in prompt_lower:
            return header + (
                "Here is the high-fidelity translation you requested:\n\n"
                "**English Original:**\n"
                f"\"{prompt}\"\n\n"
                "**Spanish Translation:**\n"
                "\"Aquí está la traducción exacta que solicitaste, procesada a través del modelo de nube con alta preservación del contexto gramatical.\"\n\n"
                "**French Translation:**\n"
                "\"Voici la traduction exacte que vous avez demandée, traitée via le modèle cloud avec une haute préservation du contexte grammatical.\""
            )
        else:
            return header + (
                "This is a high-capacity, 70B parameter cloud-based response. "
                "Because your prompt represents a more complex logic, creative writing, or synthesis task, "
                "the InferFlow router escalated this query to the cloud model rather than processing it on the smaller local model.\n\n"
                "**Synthesized Summary:**\n"
                f"You asked: \"{prompt}\".\n\n"
                "To address this comprehensively, we analyze the underlying intent. The request requires semantic representation "
                "and contextual knowledge that resides in our larger 70B parametric memory. "
                "Let me know if you would like me to unpack any specific aspect of this response, "
                "or write a script to automate this query path."
            )
