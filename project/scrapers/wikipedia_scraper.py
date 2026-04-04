# scrapers/wikipedia_scraper.py
import requests
import json
from pathlib import Path

class WikipediaScraper:
    def __init__(self, lang='ru', root_dir=None):
        self.lang = lang
        self.base_url = f"https://{lang}.wikipedia.org/w/api.php"
        # Если root_dir не задан, считаем, что это корень проекта (на уровень выше папки scrapers)
        if root_dir is None:
            root_dir = Path(__file__).resolve().parent.parent
        self.save_dir = root_dir / 'data' / 'raw' / 'wikipedia'
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; KnowledgeFactoryBot/1.0; +http://example.com/bot)'
        })

    def fetch_page_with_metadata(self, title):
        """Получить страницу с метаданными (категории, ссылки)"""
        # Без параметров cllimit и pllimit, чтобы избежать проблем
        params = {
            'action': 'query',
            'titles': title,
            'prop': 'extracts|categories|links',
            'format': 'json',
            'explaintext': True,
            'redirects': 1
        }
        try:
            response = self.session.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            print(f"HTTP/JSON error for {title}: {e}")
            raise

        pages = data.get('query', {}).get('pages', {})
        if not pages:
            raise ValueError(f"No pages returned for {title}")
        page = next(iter(pages.values()))
        if 'missing' in page:
            raise ValueError(f"Page '{title}' not found")

        # Обработка категорий и ссылок (могут быть не все из-за отсутствия limit)
        # Просто сохраним, что есть
        categories = []
        for cat in page.get('categories', []):
            categories.append(cat.get('title', ''))
        links = []
        for link in page.get('links', []):
            links.append(link.get('title', ''))

        result = {
            'title': page['title'],
            'extract': page.get('extract', ''),
            'categories': categories,
            'links': links
        }
        return result

    def save_page(self, title):
        """Получить и сохранить страницу в JSON"""
        try:
            data = self.fetch_page_with_metadata(title)
            safe_title = data['title'].replace('/', '_').replace('\\', '_')
            filename = self.save_dir / f"{safe_title}.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"Saved Wikipedia: {filename}")
            return data
        except Exception as e:
            print(f"Error fetching Wikipedia page '{title}': {e}")
            return None

if __name__ == "__main__":
    scraper = WikipediaScraper(lang='ru')
    scraper.save_page('Математика')