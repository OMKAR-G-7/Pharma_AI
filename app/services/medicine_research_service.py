from datetime import datetime, timezone
from typing import Any
from io import BytesIO
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Official Indian regulatory sources.
# These sources provide regulatory context, not automatic
# product-specific prescription classifications.

REGULATORY_SOURCES = {
    "IN": [
        {
            "source_name": "CDSCO - Drugs Rules, 1945",
            "source_url": (
    "https://cdsco.gov.in/opencms/opencms/en/Acts-and-rules/Drugs-Rules/"
),
            "authority": "CDSCO",
            "source_type": "REGULATORY",
            "description": (
                "Official page containing the Drugs Rules, 1945 "
                "and related amendments."
            ),
        },
        {
            "source_name": "CDSCO - Drugs Rules 1945 (2024)",
            "source_url": (
    "https://cdsco.gov.in/opencms/resources/"
    "UploadCDSCOWeb/2022/drug_rules/"
    "Drugs%20Rules%201945_2024%2009.pdf"
),
            "authority": "CDSCO",
            "source_type": "REGULATORY_DOCUMENT",
            "description": (
                "Compiled Drugs Rules, 1945, amended up to "
                "1 July 2024."
            ),
        },
        {
            "source_name": "PIB - Schedule H1 Explanation",
            "source_url": (
                "https://www.pib.gov.in/newsite/PrintRelease.aspx"
                "?lang=2&reg=48&relid=101251"
            ),
            "authority": "Press Information Bureau",
            "source_type": "GOVERNMENT_GUIDANCE",
            "description": (
                "Government explanation of Schedule H, H1 "
                "and X requirements."
            ),
        },
    ]
}

import requests
from bs4 import BeautifulSoup


def fetch_regulatory_source(source: dict[str, Any]) -> dict[str, Any]:
    """
    Fetch and extract readable text from an official regulatory source.
    Does not classify medicines or determine prescription status.
    """

    try:
        response = requests.get(
            source["source_url"],
            timeout=30,
            headers={
                "User-Agent": "PharmAgent-Research/1.0"
            }
        )

        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()

        if "pdf" in content_type or source["source_url"].lower().endswith(".pdf"):

            reader = PdfReader(BytesIO(response.content))

            pages = []

            for page_number, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""

                if page_text.strip():
                    pages.append({
                        "page_number": page_number,
                        "text": page_text.strip()
                    })

            if not pages:
                return {
                    "source_name": source["source_name"],
                    "source_url": source["source_url"],
                    "status": "PDF_NO_TEXT",
                    "content": None,
                    "pages": [],
                    "message": "PDF contains no extractable text."
                }

            return {
                "source_name": source["source_name"],
                "source_url": source["source_url"],
                "status": "PDF_SUCCESS",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "content_type": content_type,
                "total_pages": len(reader.pages),
                "extracted_pages": len(pages),
                "pages": pages,
                "content": "\n".join(
                    f"Page {p['page_number']}: {p['text']}"
                    for p in pages
                ),
                "message": "PDF text extracted successfully."
            }

        soup = BeautifulSoup(response.text, "html.parser")

        for element in soup(["script", "style", "nav", "footer"]):
            element.decompose()

        extracted_text = soup.get_text(separator=" ", strip=True)

        if not extracted_text:
            return {
                "source_name": source["source_name"],
                "source_url": source["source_url"],
                "status": "EMPTY_CONTENT",
                "content": None,
                "message": "The source returned no readable text."
            }

        return {
            "source_name": source["source_name"],
            "source_url": source["source_url"],
            "status": "SUCCESS",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "content_type": content_type,
            "content": extracted_text[:50000],
            "message": "Source content retrieved successfully."
        }

    except requests.RequestException as exc:
        return {
            "source_name": source.get("source_name", "Unknown"),
            "source_url": source.get("source_url"),
            "status": "FETCH_FAILED",
            "content": None,
            "message": str(exc)
        }


def fetch_all_regulatory_sources(
    jurisdiction: str = "IN"
) -> dict[str, Any]:
    """
    Retrieve all configured regulatory sources for a jurisdiction.
    """

    registry = get_regulatory_sources(jurisdiction)

    if registry["status"] != "AVAILABLE":
        return registry

    results = [
        fetch_regulatory_source(source)
        for source in registry["sources"]
    ]

    return {
        "jurisdiction": jurisdiction.upper(),
        "results": results,
        "total_sources": len(results),
        "successful_sources": sum(
            result["status"] == "SUCCESS"
            for result in results
        ),
        "pdf_sources": sum(
            result["status"] == "PDF_RETRIEVED"
            for result in results
        ),
        "failed_sources": sum(
            result["status"] == "FETCH_FAILED"
            for result in results
        )
    }


def get_regulatory_sources(
    jurisdiction: str = "IN",
) -> dict[str, Any]:
    """
    Return the configured regulatory sources for a jurisdiction.

    This function does not determine whether a medicine
    requires a prescription.
    """

    jurisdiction = jurisdiction.strip().upper()

    sources = REGULATORY_SOURCES.get(jurisdiction)

    if not sources:
        return {
            "jurisdiction": jurisdiction,
            "status": "UNSUPPORTED",
            "sources": [],
            "message": (
                "No authoritative regulatory sources are "
                "configured for this jurisdiction."
            ),
        }

    return {
        "jurisdiction": jurisdiction,
        "status": "AVAILABLE",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "sources": sources,
        "message": (
            "Regulatory source references retrieved. "
            "Product-specific verification is still required."
        ),
    }

def chunk_regulatory_documents(
    research_result: dict[str, Any],
    chunk_size: int = 1200,
    chunk_overlap: int = 200
) -> list[dict[str, Any]]:
    """
    Split regulatory documents into searchable chunks.

    Preserve source information and PDF page numbers.
    """

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    chunks = []

    for source in research_result.get("results", []):

        if source["status"] == "PDF_SUCCESS":

            for page in source.get("pages", []):

                page_text = page["text"]

                text_chunks = splitter.split_text(page_text)

                for index, text_chunk in enumerate(text_chunks):

                    chunks.append({
                        "chunk_id": (
                            f"{source['source_name']}_"
                            f"page_{page['page_number']}_"
                            f"chunk_{index}"
                        ),
                        "source_name": source["source_name"],
                        "source_url": source["source_url"],
                        "page_number": page["page_number"],
                        "jurisdiction": research_result["jurisdiction"],
                        "content": text_chunk
                    })

        elif source["status"] == "SUCCESS":

            text_chunks = splitter.split_text(
                source.get("content", "")
            )

            for index, text_chunk in enumerate(text_chunks):

                chunks.append({
                    "chunk_id": (
                        f"{source['source_name']}_chunk_{index}"
                    ),
                    "source_name": source["source_name"],
                    "source_url": source["source_url"],
                    "page_number": None,
                    "jurisdiction": research_result["jurisdiction"],
                    "content": text_chunk
                })

    return chunks