import chromadb

def inspect_db(path):
    try:
        client = chromadb.PersistentClient(path=path)
        colls = client.list_collections()
        print(f"=== DB at {path} ===")
        for c in colls:
            count = c.count()
            print(f"  Collection: {c.name}, Count: {count}")
            if count > 0:
                sample = c.peek(1)
                print(f"    Sample id: {sample['ids']}")
                if sample['metadatas']:
                    print(f"    Sample metadata: {sample['metadatas'][0]}")
    except Exception as e:
        print(f"Error inspecting {path}: {e}")

inspect_db("data/chroma_db")
inspect_db("data/chroma_db_v2")
