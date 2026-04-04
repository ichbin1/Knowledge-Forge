# processing/extract_texts.py
import json
from pathlib import Path
from typing import List, Dict
import pandas as pd
from tqdm import tqdm

class TextExtractor:
    def __init__(self, raw_data_dir: Path, output_dir: Path):
        self.raw_data_dir = Path(raw_data_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def extract_wikipedia(self) -> List[Dict]:
        """Извлечь тексты из JSON-файлов Wikipedia"""
        wiki_dir = self.raw_data_dir / 'wikipedia'
        if not wiki_dir.exists():
            return []
        
        records = []
        for file_path in wiki_dir.glob('*.json'):
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            records.append({
                'source': 'wikipedia',
                'title': data.get('title', file_path.stem),
                'content': data.get('extract', ''),
                'categories': data.get('categories', []),
                'links': data.get('links', [])
            })
        return records
    
    def extract_youtube(self) -> List[Dict]:
        """Извлечь тексты из JSON-файлов YouTube (транскрипты)"""
        yt_dir = self.raw_data_dir / 'youtube'
        if not yt_dir.exists():
            return []
        
        records = []
        for file_path in yt_dir.glob('*.json'):
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            transcript = data.get('transcript', [])
            # объединяем текст субтитров
            content = ' '.join([item.get('text', '') for item in transcript]) if transcript else ''
            if content.strip():
                records.append({
                    'source': 'youtube',
                    'title': data.get('title', file_path.stem),
                    'content': content,
                    'description': data.get('description', ''),
                    'channel': data.get('channel_title', '')
                })
        return records
    
    def save_to_csv(self, records: List[Dict], filename: str):
        """Сохранить извлечённые тексты в CSV для дальнейшего использования"""
        df = pd.DataFrame(records)
        output_path = self.output_dir / filename
        df.to_csv(output_path, index=False, encoding='utf-8')
        print(f"Saved {len(records)} records to {output_path}")
        return df

    def run(self):
        print("Extracting texts from Wikipedia...")
        wiki_records = self.extract_wikipedia()
        print(f"Extracted {len(wiki_records)} Wikipedia articles")
        
        print("Extracting texts from YouTube...")
        yt_records = self.extract_youtube()
        print(f"Extracted {len(yt_records)} YouTube videos")
        
        all_records = wiki_records + yt_records
        self.save_to_csv(all_records, "all_texts.csv")
        return all_records

if __name__ == "__main__":
    # Пример запуска
    root_dir = Path(__file__).parent.parent
    raw_dir = root_dir / 'data' / 'raw'
    processed_dir = root_dir / 'data' / 'processed'
    extractor = TextExtractor(raw_dir, processed_dir)
    extractor.run()