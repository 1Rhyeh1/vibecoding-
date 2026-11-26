"""Entry point: python run.py [--port 8000] [--rebuild]."""
import argparse

from app import config
from app.rag import pipeline
from app.server import create_server


def main():
    parser = argparse.ArgumentParser(description="文献阅读与整理助手")
    parser.add_argument("--host", default=config.HOST, help="监听地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=config.PORT, help="端口，默认 8000")
    parser.add_argument("--rebuild", action="store_true", help="强制重建 PDF 索引")
    args = parser.parse_args()

    if args.rebuild:
        index = pipeline.rebuild_index()
        print(f"索引已重建：{index['n_chunks']} 个片段")

    server = create_server(args.host, args.port)
    papers = pipeline.get_papers()
    stats = pipeline.index_stats()
    print(f"文献阅读与整理助手已启动：http://{args.host}:{args.port}")
    print(f"语料：{len(papers)} 篇论文，{stats['n_chunks']} 个片段，索引：{stats['index_file']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止服务")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()