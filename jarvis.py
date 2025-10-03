#
# jarvis.py - A Multilingual, Class-Based AI Voice Assistant (with News & Calculator)
#

import os
import re
import datetime
import webbrowser
import wikipedia
import wolframalpha
import requests
import google.generativeai as genai
from dotenv import load_dotenv
from gtts import gTTS
from playsound import playsound
from googletrans import Translator, LANGUAGES

# Note: SpeechRecognition is only imported if not in text-only mode
try:
    import speech_recognition as sr
except ImportError:
    sr = None

class JarvisAssistant:
    def __init__(self, text_mode=False):
        load_dotenv()
        self.text_mode = text_mode or (sr is None)
        if sr is None and not text_mode:
            print("Warning: SpeechRecognition library not found. Forcing text mode.")

        self.language_code = 'en'
        self.translator = Translator()
        
        self.wolfram_client = self._initialize_wolfram()
        self.llm_model = self._initialize_gemini()

    # --- Initialization Methods ---
    def _initialize_wolfram(self):
        try:
            app_id = os.getenv("URTVTLXYE9")
            if not app_id: return None
            return wolframalpha.Client(app_id)
        except Exception as e:
            print(f"Error initializing WolframAlpha client: {e}")
            return None

    def _initialize_gemini(self):
        try:
            api_key = os.getenv("AIzaSyD47HronnFqjqKs-KzDTH4bjxjhnBLMSL4")
            if not api_key: return None
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("models/gemini-pro-latest")
            print("Gemini LLM configured ✅")
            return model
        except Exception as e:
            print(f"Error initializing Gemini LLM: {e}")
            return None

    # --- Core I/O Methods ---
    def speak(self, text: str, lang: str):
        if not text: return
        print(f"Jarvis ({lang}): {text}")
        try:
            tts = gTTS(text=text, lang=lang)
            tts.save("response.mp3")
            playsound("response.mp3")
            os.remove("response.mp3")
        except Exception as e:
            print(f"Error in gTTS or playsound: {e}")

    def _listen(self) -> str:
        if sr is None: return ""
        r = sr.Recognizer()
        with sr.Microphone() as source:
            print(f"Listening in {LANGUAGES.get(self.language_code, 'Unknown')}...")
            r.adjust_for_ambient_noise(source, duration=1)
            try:
                audio = r.listen(source, timeout=5, phrase_time_limit=8)
            except sr.WaitTimeoutError:
                return ""
            
        try:
            print("Recognizing...")
            query = r.recognize_google(audio, language=self.language_code)
            print(f"User said: {query}\n")
            return query.lower()
        except sr.UnknownValueError:
            print("Speech not understood ❌")
            return ""
        except sr.RequestError as e:
            print(f"Google API error: {e}")
            return ""
        
    def _translate(self, text: str, src: str, dest: str) -> str:
        try:
            return self.translator.translate(text, src=src, dest=dest).text
        except Exception as e:
            print(f"Translation error: {e}")
            return text

    # --- Command & Query Methods (operate on English text) ---
    def _open_youtube(self): self.speak("Opening YouTube...", 'en') ; webbrowser.open("https://www.youtube.com")
    def _open_google(self): self.speak("Opening Google...", 'en') ; webbrowser.open("https://www.google.com")
    def _get_time(self):
        str_time = datetime.datetime.now().strftime("%H:%M:%S")
        self.speak(f"Sir, the time is {str_time}", 'en')

    def _search_wikipedia(self, query: str) -> str:
        search_term = query.replace("wikipedia", "").strip()
        try:
            results = wikipedia.summary(search_term, sentences=2, auto_suggest=False)
            return f"According to Wikipedia: {results}"
        except Exception as e:
            return f"Sorry, I could not find any results on Wikipedia. Error: {e}"

    def _calculate(self, query: str) -> str | None:
        match = re.search(r'(\d+)\s*([\+\-\*\/])\s*(\d+)', query)
        if match:
            try:
                result = eval(match.group(0))
                return f"The result is {result}"
            except:
                return None
        return None

    def _get_news(self) -> str:
        """Fetches top 5 Indian news headlines and summarizes them with the LLM."""
        news_api_key = os.getenv("NEWS_API_KEY")
        if not news_api_key:
            return "News API key is not configured. Please add it to your .env file."
        
        url = f"https://newsapi.org/v2/top-headlines?country=in&apiKey={news_api_key}"
        try:
            response = requests.get(url)
            response.raise_for_status() # Raise an exception for bad status codes
            news_data = response.json()
            articles = news_data.get("articles", [])
            if not articles:
                return "I couldn't find any top headlines at the moment."

            headlines = [article['title'] for article in articles[:5]] # Get top 5 headlines
            
            # Use the LLM to summarize the headlines
            summary_prompt = f"You are a news anchor. Briefly summarize these top 5 Indian headlines in a single, concise paragraph: {'; '.join(headlines)}"
            
            if self.llm_model:
                news_summary = self.llm_model.generate_content(summary_prompt).text
                return news_summary.strip()
            else:
                return "The AI model is offline, so I cannot summarize the news."

        except requests.exceptions.RequestException as e:
            return f"Sorry, I couldn't connect to the news service. Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred while fetching news: {e}"

    def _process_ai_query(self, query: str) -> str:
        """Processes a query using WolframAlpha first, then Gemini as a fallback."""
        if self.wolfram_client:
            try:
                res = self.wolfram_client.query(query)
                answer = next(res.results).text
                return f"According to my calculations: {answer}"
            except (StopIteration, AttributeError):
                pass
        
        if self.llm_model:
            try:
                response = self.llm_model.generate_content(query)
                return response.text.strip()
            except Exception as e: return f"An error occurred with the AI model: {e}"
        return "Sorry, my AI capabilities are offline."

    def run(self):
        self.speak("Please specify your language code, or press Enter for English.", 'en')
        print("Examples: en (English), hi (Hindi), ta (Tamil), te (Telugu)")
        lang_input = input("Enter language code: ").lower().strip()
        self.language_code = lang_input if lang_input in LANGUAGES else 'en'
        
        greeting = self._translate("Jarvis is online and ready.", 'en', self.language_code)
        self.speak(greeting, self.language_code)

        while True:
            query_original_lang = self._listen() if not self.text_mode else input("Type command: ").lower()
            if not query_original_lang: continue

            query_en = self._translate(query_original_lang, self.language_code, 'en')
            print(f"Translated query to English: '{query_en}'")

            response_en = ""

            if query_en in ["exit", "quit", "stop"]:
                response_en = "Goodbye, Sir. System shutting down."
            
            elif "open youtube" in query_en: self._open_youtube(); continue
            elif "open google" in query_en: self._open_google(); continue
            elif "the time" in query_en: self._get_time(); continue
            
            # Check for news command
            elif "news" in query_en or "headlines" in query_en:
                thinking_text = self._translate("Getting the latest headlines...", 'en', self.language_code)
                self.speak(thinking_text, self.language_code)
                response_en = self._get_news()

            else:
                calculation_result = self._calculate(query_en)
                if calculation_result:
                    response_en = calculation_result
                elif "wikipedia" in query_en:
                    response_en = self._search_wikipedia(query_en)
                else:
                    thinking_text = self._translate("Thinking...", 'en', self.language_code)
                    self.speak(thinking_text, self.language_code)
                    response_en = self._process_ai_query(query_en)
            
            final_response = self._translate(response_en, 'en', self.language_code)
            self.speak(final_response, self.language_code)
            
            if query_en in ["exit", "quit", "stop"]:
                break

if __name__ == "__main__":
    jarvis = JarvisAssistant(text_mode=False)
    jarvis.run()