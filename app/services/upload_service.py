from fastapi import UploadFile, HTTPException

from app.core.logger import logger
from app.ingestion.ingestion import upload_and_inge
def process_upload(file: UploadFile):
    """
    Upload service entry point.
    """

    try:

        logger.info(
            "========== FILE UPLOAD STARTED =========="
        )


        result = upload_and_ingest(
            file
        )


        logger.info(
            "Upload completed successfully."
        )


        return result


    except HTTPException:
        raise


    except Exception as e:

        logger.exception(
            "Upload service failed."
        )

        raise HTTPException(
            status_code=500,
            detail=f"Upload failed: {str(e)}"
        )