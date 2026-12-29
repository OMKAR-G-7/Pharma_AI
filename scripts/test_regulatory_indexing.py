from app.services.medicine_research_service import (
    fetch_all_regulatory_sources,
    chunk_regulatory_documents
)

from app.services.vector_store_service import (
    index_regulatory_chunks,
    search_regulatory_evidence
)


print("Fetching regulatory sources...")

research = fetch_all_regulatory_sources("IN")

print("Chunking documents...")

chunks = chunk_regulatory_documents(research)

print("Total chunks:", len(chunks))

print("Indexing documents into ChromaDB...")

result = index_regulatory_chunks(chunks)

print("\nINDEXING RESULT")
print(result)

print("\nTESTING SEMANTIC SEARCH")

evidence = search_regulatory_evidence(
    query="Which medicines are covered under Schedule H?",
    jurisdiction="IN",
    top_k=5
)

for index, item in enumerate(evidence, start=1):

    print(f"\nEvidence {index}")
    print("Source:", item["source_name"])
    print("Page:", item["page_number"])
    print("Distance:", item["distance"])
    print("Content:", item["content"][:500])