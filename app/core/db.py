import os

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings
from langchain_postgres import PGVector

from app.core.logger import logger


load_dotenv()


PG_CONNECTION = os.getenv("PG_CONNECTION_STRING")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")


def get_embeddings() -> OpenAIEmbeddings:
    """
    Initialize and return embedding model.
    """

    try:

        if not EMBEDDING_MODEL:
            raise ValueError(
                "Embedding configuration is missing."
            )


        logger.info(
            "Loading embedding model..."
        )


        embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL,
            dimensions=1536,
        )


        logger.info(
            "Embedding model loaded successfully."
        )


        return embeddings


    except Exception as e:

        logger.exception(
            "Embedding initialization failed: %s",
            str(e)
        )


        raise RuntimeError(
            "Unable to process document. "
            "Please verify configuration."
        )



def get_vector_store(
    collection_name: str,
    pre_delete_collection: bool = False,
) -> PGVector:
    """
    Initialize and return vector store.
    """

    try:

        if not PG_CONNECTION:
            raise ValueError(
                "Storage configuration is missing."
            )


        logger.info(
            "Connecting to document storage."
        )


        vector_store = PGVector(
            collection_name=collection_name,
            connection=PG_CONNECTION,
            embeddings=get_embeddings(),
            use_jsonb=True,
            pre_delete_collection=pre_delete_collection,
        )


        logger.info(
            "Document storage connected successfully."
        )


        return vector_store


    except Exception as e:

        logger.exception(
            "Storage connection failed: %s",
            str(e)
        )


        raise RuntimeError(
            "Unable to save document. "
            "Please verify Connection string configuration."
        )