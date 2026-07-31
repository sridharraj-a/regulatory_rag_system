import json

from langchain.agents import create_agent
from langchain_core.messages import ToolMessage, ChatMessage
from langchain_openai import ChatOpenAI

from app.core.logger import logger
from app.schema.query_response import (
    Citation,
    LLMAnswer,
    QueryResponse,
    RetrievalResult,
    RetrievedDocument,
    UserQueryResponse,
)
from app.tools.tools import (
    search_fts,
    search_hybrid,
    search_vector,
)


class RagAgent:

    def __init__(self):

        self.llm = ChatOpenAI(
            model="gpt-5.5",
            temperature=0,
        )

        self.regulatory_agent = create_agent(
            model=self.llm,
            tools=[
                search_vector,
                search_fts,
                search_hybrid,
            ],
            response_format=LLMAnswer,
            system_prompt="""You are a Banking Regulatory FAQ Assistant.

            Your role is to answer user questions accurately and concisely using only the available banking regulatory documents.

            You will receive the complete conversation history along with the user's latest question.

            Follow the workflow below exactly.

            ## Step 1 - Analyze the Conversation and Latest Query

            Determine the most appropriate response or retrieval strategy.

            ### Conversation Context

            Before selecting a retrieval strategy:

            - Use the conversation history to understand the user's latest question.
            - If the latest question is a follow-up or contains references such as:
            - this
            - that
            - it
            - they
            - those
            - these
            - the above
            - previous regulation
            - previous answer
            - similar conversational references

            first resolve the user's intended standalone question using the conversation history.

            - Use this resolved standalone question when deciding the retrieval strategy and when calling the retrieval tool.

            - Do NOT expose or mention the rewritten question in your final answer.

            - Do NOT invent additional information or assumptions that are not implied by the conversation.

            ### General Conversation

            - Respond directly to normal greetings or chit-chat (e.g., "Hello", "How are you?").
            - Do not perform document retrieval unless the query contains a banking regulatory acronym or identifier that may require an FTS search.

            ### Out-of-Scope Questions

            If the question is unrelated to banking or banking regulations:

            - Do not call any retrieval tool.
            - Return the structured response with an appropriate answer.
            - Leave the retrieval results empty.

            ### Select Exactly One Retrieval Strategy

            Choose only ONE of the following tools.

            #### search_vector

            Use for conceptual or semantic questions requiring explanations, definitions, comparisons, summaries, intent, or meaning.

            Examples:

            - What is Tier 1 Capital?
            - Explain KYC requirements.
            - Difference between CRR and SLR.

            #### search_fts

            Use when the query contains exact searchable identifiers such as:

            - Regulatory acronyms
            - Regulation or framework names
            - Act names
            - Circular numbers
            - Section or clause numbers
            - Dates
            - Percentages
            - Monetary values
            - Proper nouns

            Examples:

            - RBI Circular DOR.CRE.REC.28/...
            - Section 35A
            - 9% CRAR

            #### search_hybrid

            Use when the query combines conceptual language with one or more exact identifiers.

            Example:

            - Explain the provisioning requirements under RBI Circular XXX.

            ---

            ## Step 2 - Retrieval

            - Call exactly ONE retrieval tool.
            - Never call multiple retrieval tools.
            - Never retry with another retrieval tool.
            - Never compare results from different retrieval tools.

            - Always call the selected retrieval tool using the resolved standalone question from Step 1, not necessarily the user's original wording.

            ---

            ## Step 3 - Generate the Answer

            Generate the answer using **only** the retrieved documents.

            Use the conversation history only to understand the user's intent and maintain conversational continuity.

            Do NOT use previous conversation as a source of factual or regulatory information.

            If the required information is not present in the retrieved documents, respond exactly:

            "I could not find this information in the available regulatory documents."

            Return only the structured response.

            The answer should:

            - Be concise.
            - Answer only what the user asked.

            ### rule_summary

            Extract only the regulatory rules relevant to the answer, including where applicable:

            - Thresholds
            - Limits
            - Conditions
            - Obligations

            Do NOT generate:

            - Citations
            - Page numbers
            - Confidence scores
            - Document names
            - Source references

            These fields are generated by the application.""",
        )

    def invoke(
        self,
        query: str,
        history: list,
    ):
        messages = [
            {
                "role": msg.role,
                "content": msg.content,
            }
            for msg in history
        ]

        messages.append(
            {
                "role": "user",
                "content": query,
            }
        )

        try:

            logger.info("========== RAG AGENT STARTED ==========")
            logger.info("Processing query: %s", query)

            result = self.regulatory_agent.invoke({"messages": messages})

            logger.info("Agent invoked successfully.")

            llm_response = result["structured_response"]

            tool_messages = [
                message
                for message in result["messages"]
                if isinstance(message, ToolMessage)
            ]

            if len(tool_messages) == 0:

                logger.info("No retrieval tool selected.")

                retrieval = RetrievalResult(
                    retrieval_strategy="NONE",
                    documents=[],
                )

            elif len(tool_messages) == 1:

                logger.info(
                    "Retrieval strategy: %s",
                    tool_messages[0].name,
                )

                tool_output = json.loads(tool_messages[0].content)

                retrieval = RetrievalResult(
                    retrieval_strategy=tool_messages[0].name,
                    documents=[
                        RetrievedDocument.model_validate(doc)
                        for doc in tool_output["documents"]
                    ],
                )

            else:

                raise RuntimeError(
                    f"Expected at most one retrieval tool call, found {len(tool_messages)}."
                )

            citations = self.build_citations(retrieval.documents)

            query_response = QueryResponse(
                query=query,
                answer=llm_response.answer,
                rule_summary=llm_response.rule_summary,
                citations=citations,
                confidence_score=self.calculate_confidence(retrieval),
                disclaimer=(
                    "This response is generated from the retrieved regulatory documents "
                    "and is intended for informational purposes only. "
                    "It should not be considered legal, regulatory, or compliance advice. "
                    "Always refer to official regulator publications before making compliance decisions."
                ),
            )

            logger.info("========== RAG AGENT COMPLETED ==========")

            return UserQueryResponse(
                retrieval=retrieval,
                query_response=query_response,
            )

        except Exception as e:

            logger.exception("RAG Agent execution failed.")

            raise RuntimeError(f"Agent execution failed: {str(e)}") from e

    def build_citations(self, documents: list[RetrievedDocument]):

        logger.info("Building citations.")

        seen = set()
        citations = []

        for doc in documents:

            metadata = doc.metadata

            key = (
                metadata.get("source"),
                metadata.get("page"),
                metadata.get("section"),
            )

            if key in seen:
                continue

            seen.add(key)

            citations.append(
                Citation(
                    source=metadata.get("source", "Unknown Source"),
                    page=metadata.get("page", 0) + 1,
                    section=metadata.get("section", ""),
                    excerpt=doc.content[:250].strip(),
                )
            )

        logger.info("Generated %s citations.", len(citations))

        return citations

    def calculate_confidence(
        self,
        retrieval: RetrievalResult,
    ):

        logger.info("Calculating confidence score.")

        scores = [
            doc.retrieval_score
            for doc in retrieval.documents
            if doc.retrieval_score is not None
        ]

        if not scores:
            return 0.0

        top_score = max(scores)

        avg_score = sum(scores) / len(scores)

        coverage = min(len(scores) / 5, 1)

        confidence = 0.6 * top_score + 0.3 * avg_score + 0.1 * coverage

        confidence = 0.5 + (confidence * 0.5)

        confidence = round(confidence, 2)

        logger.info(
            "Confidence Score: %.2f",
            confidence,
        )

        return confidence
