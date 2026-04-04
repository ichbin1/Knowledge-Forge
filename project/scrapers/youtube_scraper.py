# scrapers/youtube_scraper.py
import os
import json
from pathlib import Path
from googleapiclient.discovery import build
from youtube_transcript_api import YouTubeTranscriptApi
from dotenv import load_dotenv

load_dotenv()

class YouTubeScraper:
    def __init__(self, api_key=None, root_dir=None):
        self.api_key = api_key or os.getenv('YOUTUBE_API_KEY')
        if not self.api_key:
            raise ValueError("YouTube API key not found. Set YOUTUBE_API_KEY in .env")
        self.youtube = build('youtube', 'v3', developerKey=self.api_key)
        if root_dir is None:
            root_dir = Path(__file__).resolve().parent.parent
        self.save_dir = root_dir / 'data' / 'raw' / 'youtube'
        self.save_dir.mkdir(parents=True, exist_ok=True)

    def search_videos(self, query, max_results=10, order='relevance'):
        request = self.youtube.search().list(
            part='snippet',
            q=query,
            maxResults=max_results,
            type='video',
            order=order
        )
        response = request.execute()
        videos = []
        for item in response['items']:
            video_id = item['id']['videoId']
            videos.append({
                'id': video_id,
                'title': item['snippet']['title'],
                'description': item['snippet']['description'],
                'published_at': item['snippet']['publishedAt'],
                'channel_title': item['snippet']['channelTitle']
            })
        return videos

    def get_video_details(self, video_id):
        request = self.youtube.videos().list(
            part='contentDetails,statistics',
            id=video_id
        )
        response = request.execute()
        if not response['items']:
            return {}
        item = response['items'][0]
        return {
            'duration': item['contentDetails']['duration'],
            'view_count': int(item['statistics'].get('viewCount', 0)),
            'like_count': int(item['statistics'].get('likeCount', 0)),
            'comment_count': int(item['statistics'].get('commentCount', 0))
        }

    def get_transcript(self, video_id, languages=['ru', 'en']):
        try:
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
            for lang in languages:
                try:
                    transcript = transcript_list.find_transcript([lang])
                    return transcript.fetch()
                except:
                    continue
            for transcript in transcript_list:
                if transcript.is_generated:
                    return transcript.fetch()
            return []
        except Exception as e:
            print(f"No transcript for {video_id}: {e}")
            return []

    def save_video_data(self, query, video):
        video_id = video['id']
        details = self.get_video_details(video_id)
        transcript = self.get_transcript(video_id)
        video_data = {
            'query': query,
            **video,
            'details': details,
            'transcript': transcript
        }
        filename = self.save_dir / f"{video_id}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(video_data, f, ensure_ascii=False, indent=2)
        print(f"Saved YouTube: {filename}")

    def scrape_topic(self, topic, max_videos=10):
        videos = self.search_videos(topic, max_results=max_videos)
        for video in videos:
            self.save_video_data(topic, video)

if __name__ == "__main__":
    scraper = YouTubeScraper()
    scraper.scrape_topic('математика', max_videos=3)