# scrapers/crawler.py
import argparse
from pathlib import Path
from wikipedia_scraper import WikipediaScraper
from youtube_scraper import YouTubeScraper

# Корень проекта (папка, где находится папка scrapers)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

def main():
    parser = argparse.ArgumentParser(description='Crawl educational content')
    parser.add_argument('--source', choices=['wikipedia', 'youtube', 'both'], default='both')
    parser.add_argument('--topics', nargs='+', help='List of topics to crawl')
    parser.add_argument('--topics-file', type=Path, help='File with one topic per line')
    parser.add_argument('--lang', default='ru', help='Wikipedia language')
    parser.add_argument('--max-videos', type=int, default=5, help='Max videos per topic')
    args = parser.parse_args()

    # Загрузка тем
    topics = args.topics
    if args.topics_file:
        # Путь к topics-file может быть относительным. Сначала пробуем относительно текущей директории,
        # потом относительно корня проекта, затем относительно папки скрипта.
        topics_file = args.topics_file
        if not topics_file.is_absolute():
            # Пробуем относительно текущей рабочей директории
            if topics_file.exists():
                pass
            else:
                # Пробуем относительно корня проекта
                topics_file = PROJECT_ROOT / args.topics_file
                if not topics_file.exists():
                    # Пробуем относительно папки скрипта (на случай, если файл лежит рядом со скриптом)
                    topics_file = Path(__file__).parent / args.topics_file
        if not topics_file.exists():
            print(f"Topics file not found: {topics_file}")
            return
        with open(topics_file, 'r', encoding='utf-8') as f:
            topics = [line.strip() for line in f if line.strip()]

    if not topics:
        print("No topics provided. Use --topics or --topics-file")
        return

    # Создаём папку data в корне проекта, если её нет (скраперы сделают это сами, но на всякий случай)
    (PROJECT_ROOT / 'data' / 'raw').mkdir(parents=True, exist_ok=True)

    if args.source in ('wikipedia', 'both'):
        wiki = WikipediaScraper(lang=args.lang, root_dir=PROJECT_ROOT)
        for topic in topics:
            print(f"\nScraping Wikipedia: {topic}")
            wiki.save_page(topic)

    if args.source in ('youtube', 'both'):
        try:
            yt = YouTubeScraper(root_dir=PROJECT_ROOT)
            for topic in topics:
                print(f"\nScraping YouTube: {topic}")
                yt.scrape_topic(topic, max_videos=args.max_videos)
        except ValueError as e:
            print(f"YouTube scraper error: {e}")

if __name__ == "__main__":
    main()