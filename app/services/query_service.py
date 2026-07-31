from fastapi import HTTPException
from app.schema.query_request import QueryRequest
from app.agents.rag_agent import invoke_rag
from app.core.logger import logger


class QueryService:

    # def __init__(self):

    #     self.agent = RagAgent()

    def query(self, request: QueryRequest):

        try:

            logger.info("========== QUERY STARTED ==========")

            if not request.query.strip():

                raise HTTPException(status_code=400, detail="Query cannot be empty.")

            logger.info("User Query: %s", request.query)

            # response = self.agent.invoke(
            #     query=request.query,
            #     history=request.history,
            # )

            # logger.info("========== QUERY COMPLETED ==========")
            # # print(response.status_code)
            # # print(response.text)

            return invoke_rag(
                query=request.query,
                history=request.history,
            )

        except HTTPException:
            raise

        except Exception as e:

            logger.exception("Query Service failed.")

            raise HTTPException(
                status_code=500, detail=f"Query processing failed: {str(e)}"
            ) from e
