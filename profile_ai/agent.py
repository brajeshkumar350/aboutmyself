from __future__ import annotations

import hashlib
import uuid
from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from profile_ai.config import Settings
from profile_ai.infrastructure import VectorStore


class AgentState(TypedDict):
    question: str
    profile_id: str
    contexts: list[str]
    answer: str


class ProfileAgent:
    def __init__(self, settings: Settings, store: VectorStore):
        self.settings = settings
        self.store = store
        self.llm = (
            ChatGroq(
                model=settings.groq_model,
                api_key=settings.groq_api_key,
                temperature=0.2,
            )
            if settings.groq_api_key
            else None
        )
        self.workflow = self._build_workflow()

    def _build_workflow(self):
        graph = StateGraph(AgentState)

        def retrieve(state: AgentState) -> dict:
            return {
                "contexts": self.store.retrieve(state["profile_id"], state["question"])
            }

        def answer(state: AgentState) -> dict:
            if not self.llm:
                return {"answer": "GROQ_API_KEY is not configured."}
            context = "\n\n".join(state["contexts"])
            if not context:
                return {"answer": "No resume information was found for this profile."}
            response = self.llm.invoke(
                [
                    SystemMessage(
                        content=(
                            "Answer as a professional profile assistant using only the resume context. "
                            "Do not invent employers, dates, skills, or achievements. "
                            "If not stated, say it is not stated in the resume."
                        )
                    ),
                    HumanMessage(
                        content=f"Resume context:\n{context}\n\nQuestion:\n{state['question']}"
                    ),
                ]
            )
            return {"answer": str(response.content)}

        graph.add_node("retrieve", retrieve)
        graph.add_node("answer", answer)
        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "answer")
        graph.add_edge("answer", END)
        return graph.compile()

    def ask(self, profile_id: str, question: str) -> str:
        result = self.workflow.invoke(
            {
                "question": question,
                "profile_id": profile_id,
                "contexts": [],
                "answer": "",
            }
        )
        return result["answer"]


def create_profile_id(name: str, email: str) -> str:
    seed = f"{name.strip().lower()}|{email.strip().lower()}|{uuid.uuid4()}"
    return hashlib.sha256(seed.encode()).hexdigest()[:20]
