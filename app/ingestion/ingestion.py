import os
import re
import shutil

import tiktoken
from dotenv import load_dotenv
from fastapi import HTTPException, UploadFile
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.db import get_vector_store
from app.core.logger import logger


load_dotenv()


UPLOAD_FOLDER = os.path.join("app", "data")

ALLOWED_EXTENSIONS = {".pdf"}


try:
    encoding = tiktoken.get_encoding("cl100k_base")
except Exception:
    encoding = None


def token_length(text: str) -> int:
    """
    Returns token count for a given text.
    """

    if encoding is None:
        return len(text)

    return len(encoding.encode(text))


def clean_text(text: str) -> str:
    """
    Cleans extracted PDF text.
    """

    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    text = re.sub(r"-{3,}", " ", text)
    text = re.sub(r" {2,}", " ", text)

    return text.strip()


def save_uploaded_file(file: UploadFile) -> str:
    """
    Saves uploaded PDF file into data folder.
    """

    try:
        os.makedirs(
            UPLOAD_FOLDER,
            exist_ok=True
        )

        file_path = os.path.join(
            UPLOAD_FOLDER,
            file.filename
        )

        if os.path.exists(file_path):
            raise HTTPException(
                status_code=409,
                detail="File already exists."
            )

        logger.info(
            "Saving uploaded file: %s",
            file_path
        )

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(
                file.file,
                buffer
            )

        logger.info(
            "File saved successfully."
        )

        return file_path


    except HTTPException:
        raise


    except Exception as e:
        logger.exception(
            "Error while saving uploaded file."
        )

        raise RuntimeError(
            f"Unable to save uploaded file: {str(e)}"
        ) from e


def ingest_pdf(file_path: str) -> None:
    """
    Reads PDF, creates chunks,
    generates embeddings and stores in PGVector.
    """

    try:

        logger.info(
            "========== INGESTION STARTED =========="
        )


        if not os.path.exists(file_path):
            raise FileNotFoundError(
                "PDF file not found."
            )


        if not file_path.lower().endswith(".pdf"):
            raise ValueError(
                "Only PDF files are supported."
            )


        loader = PyPDFLoader(
            file_path
        )

        docs = loader.load()


        if not docs:
            raise ValueError(
                "PDF contains no readable content."
            )


        logger.info(
            "Loaded %s pages.",
            len(docs)
        )


        for doc in docs:

            doc.page_content = clean_text(
                doc.page_content
            )


        last_updated = os.path.getmtime(
            file_path
        )


        for doc in docs:

            doc.metadata.update(
                {
                    "source": file_path,
                    "document_extension": "pdf",
                    "page": doc.metadata.get("page"),
                    "last_updated": last_updated,
                }
            )


        splitter = RecursiveCharacterTextSplitter(
            chunk_size=512,
            chunk_overlap=100,
            length_function=token_length,
            separators=[
                "\n\n",
                "\n",
                " ",
                "",
            ],
        )


        chunks = splitter.split_documents(
            docs
        )


        if not chunks:
            raise ValueError(
                "No document chunks created."
            )


        logger.info(
            "Total chunks created: %s",
            len(chunks)
        )


        vector_store = get_vector_store(
            collection_name="reg_support_desk"
        )


        vector_store.add_documents(
            chunks
        )


        logger.info(
            "Successfully indexed %s chunks.",
            len(chunks)
        )


        logger.info(
            "========== INGESTION COMPLETED =========="
        )


    except FileNotFoundError as e:

        logger.error(
            str(e)
        )

        raise RuntimeError(
            "The uploaded document could not be found."
        )


    except ValueError as e:

        logger.error(
            str(e)
        )

        raise RuntimeError(
            "Invalid document. Please upload a valid PDF file."
        )


    except Exception as e:

        logger.exception(
            "Document ingestion failed: %s",
            str(e)
        )

        raise RuntimeError(
            "Document processing failed. Please try again."
        )


def upload_and_ingest(file: UploadFile):
    """
    Handles file validation, saving and ingestion.
    """

    try:

        if file is None:
            raise HTTPException(
                status_code=400,
                detail="No file uploaded."
            )


        if not file.filename:
            raise HTTPException(
                status_code=400,
                detail="Filename is missing."
            )


        extension = os.path.splitext(
            file.filename
        )[1].lower()


        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are supported."
            )


        file_path = save_uploaded_file(
            file
        )


        ingest_pdf(
            file_path
        )


        return {
            "status": "success",
            "message": "File uploaded and indexed successfully.",
            "file_name": file.filename,
            "location": file_path,
        }


    except HTTPException:
        raise


    except Exception as e:

        logger.exception(
            "Upload and ingestion failed."
        )

        raise RuntimeError(
            str(e)
        )