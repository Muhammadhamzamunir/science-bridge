import asyncio
import os
import base64
import json
import random
from typing import Dict, Any
from playwright.async_api import async_playwright
from PIL import Image
import io
import openai
from dotenv import load_dotenv
import logging

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LinkedInExtractor:
    def __init__(self):
        """Initialize the LinkedIn extractor with OpenAI client and browser setup"""
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is not set. Please add it to your .env file.")
        
        try:
            self.openai_client = openai.OpenAI(api_key=api_key)
        except Exception as e:
            raise ValueError(f"Failed to initia        .\venv\Scripts\Activate.ps1lize OpenAI client: {str(e)}. Please check your API key and try upgrading dependencies with 'pip install -r requirements.txt --upgrade'")
        
        
        self.playwright = None
        self.browser_context = None
        self.page = None
        self.screenshots_dir = "screenshots"
        
        os.makedirs(self.screenshots_dir, exist_ok=True)
        
    async def setup_browser(self):
        """Setup Playwright browser with appropriate options for LinkedIn"""
        try:
            if self.playwright is None:
                self.playwright = await async_playwright().start()
                
                user_data_dir = os.path.join(os.getcwd(), "browser_data")
                os.makedirs(user_data_dir, exist_ok=True)
                
                try:
                    self.browser_context = await self.playwright.chromium.launch_persistent_context(
                        user_data_dir=user_data_dir,
                        headless=False,  # Show browser window for LinkedIn login
                        args=[
                            "--no-sandbox",
                            "--disable-dev-shm-usage",
                            "--disable-gpu",
                            "--disable-software-rasterizer",
                            "--disable-background-timer-throttling",
                            "--disable-backgrounding-occluded-windows",
                            "--disable-renderer-backgrounding",
                            "--window-size=1920,1080",
                            "--disable-blink-features=AutomationControlled",
                            "--disable-web-security",
                            "--disable-features=VizDisplayCompositor",
                            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                        ],
                        viewport={"width": 1920, "height": 1080},
                        locale="en-US",
                        timezone_id="America/New_York",
                        ignore_default_args=["--enable-automation"]
                    )
                except Exception as persistent_error:
                    logger.warning(f"Persistent context failed: {persistent_error}, trying regular browser...")
                    browser = await self.playwright.chromium.launch(
                        headless=False,
                        args=[
                            "--no-sandbox",
                            "--disable-dev-shm-usage",
                            "--disable-gpu",
                            "--disable-software-rasterizer",
                            "--window-size=1920,1080",
                            "--disable-blink-features=AutomationControlled"
                        ]
                    )
                    self.browser_context = await browser.new_context(
                        viewport={"width": 1920, "height": 1080},
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    )
                
                pages = self.browser_context.pages
                if pages:
                    self.page = pages[0]
                else:
                    self.page = await self.browser_context.new_page()
                
                await self.page.set_extra_http_headers({
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                    "DNT": "1",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1"
                })
                
                await self.page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined,
                    });
                    
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5],
                    });
                    
                    Object.defineProperty(navigator, 'languages', {
                        get: () => ['en-US', 'en'],
                    });
                    
                    window.chrome = {
                        runtime: {},
                    };
                """)
                
                logger.info("Browser setup completed with Playwright (session persistence enabled)")
            else:
                logger.info("Browser session already active")
            
        except Exception as e:
            logger.error(f"Failed to setup browser: {str(e)}")
            raise Exception(f"Failed to setup browser with Playwright: {str(e)}")
        
    async def take_screenshot(self, url: str) -> str:
        """Navigate to URL and take a full-page screenshot"""
        try:
            logger.info(f"Navigating to: {url}")
            
            await asyncio.sleep(random.uniform(1, 3))
            
            await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
            
            await asyncio.sleep(random.uniform(2, 4))
            
            await self.page.mouse.move(random.randint(100, 800), random.randint(100, 600))
            await asyncio.sleep(random.uniform(1, 2))
            
            await self.page.evaluate("window.scrollTo(0, Math.random() * 500)")
            await asyncio.sleep(random.uniform(1, 3))
            
            await self.page.evaluate("window.scrollTo(0, 0)")
            await asyncio.sleep(random.uniform(1, 2))
            
            current_url = self.page.url
            if "login" in current_url or "auth" in current_url:
                logger.warning("LinkedIn login required! Please log in manually in the browser window.")
                print("\n" + "=" * 60)
                print("🔑 LINKEDIN LOGIN REQUIRED")
                print("=" * 60)
                print("The browser window has opened to LinkedIn.")
                print("Please log in manually with your LinkedIn credentials.")
                print("After logging in, the page will automatically refresh.")
                print("=" * 60)
                
                wait_time = 0
                while ("login" in self.page.url or "auth" in self.page.url) and wait_time < 120:
                    await asyncio.sleep(2)
                    wait_time += 2
                    if wait_time % 10 == 0:
                        print(f"⏳ Waiting for login... ({wait_time}s elapsed)")
                
                if "login" in self.page.url or "auth" in self.page.url:
                    raise Exception("Login timeout - please try again")
                
                await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(5)
            
            screenshot_path = os.path.join(self.screenshots_dir, f"linkedin_{hash(url)}.png")
            await self.page.screenshot(path=screenshot_path, full_page=True)
            
            logger.info(f"Screenshot saved to: {screenshot_path}")
            return screenshot_path
            
        except Exception as e:
            logger.error(f"Error taking screenshot: {str(e)}")
            raise
    
    def encode_image_to_base64(self, image_path: str) -> str:
        """Convert image to base64 for OpenAI API"""
        try:
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            logger.error(f"Error encoding image: {str(e)}")
            raise
    
    async def analyze_screenshot_with_openai(self, image_path: str, description: str) -> Dict[str, Any]:
        """Send screenshot to OpenAI for analysis and data extraction"""
        try:
            base64_image = self.encode_image_to_base64(image_path)
            
            prompt = f"""
            Analyze this LinkedIn screenshot and extract all available information in the EXACT JSON format specified below.
            
            Description: {description}
            
            You MUST return the data in this exact JSON schema structure. If any field is not available or visible in the screenshot, set it to null for strings, empty array [] for arrays, or 0 for integers:

            {{
              "linkedin_profile": {{
                "basic_information": {{
                  "full_name": "string or null",
                  "headline": "string or null",
                  "profile_picture": "string or null",
                  "location": "string or null",
                  "industry": "string or null",
                  "custom_url": "string or null",
                  "pronouns": "string or null",
                  "open_to_work": "string or null"
                }},
                "contact_information": {{
                  "email": "string or null",
                  "phone": "string or null",
                  "websites": [
                    {{
                      "label": "string",
                      "url": "string"
                    }}
                  ],
                  "linkedin_profile_url": "string or null",
                  "social_media_links": [
                    {{
                      "platform": "string",
                      "url": "string"
                    }}
                  ]
                }},
                "about": "string or null",
                "experience": [
                  {{
                    "title": "string",
                    "company": "string",
                    "location": "string or null",
                    "duration": "string",
                    "description": "string or null"
                  }}
                ],
                "education": [
                  {{
                    "school": "string",
                    "degree": "string or null",
                    "field_of_study": "string or null",
                    "duration": "string or null",
                    "activities": "string or null"
                  }}
                ],
                "skills": [
                  {{
                    "skill": "string",
                    "endorsements": 0
                  }}
                ],
                "certifications": [
                  {{
                    "name": "string",
                    "issuing_organization": "string",
                    "issue_date": "string or null",
                    "credential_id": "string or null"
                  }}
                ],
                "projects": [
                  {{
                    "name": "string",
                    "description": "string or null",
                    "duration": "string or null",
                    "associated_with": "string or null"
                  }}
                ],
                "languages": [
                  {{
                    "language": "string",
                    "proficiency": "string or null"
                  }}
                ],
                "recommendations": [
                  {{
                    "recommender": "string",
                    "relationship": "string or null",
                    "text": "string"
                  }}
                ],
                "accomplishments": [
                  {{
                    "type": "string",
                    "title": "string",
                    "details": "string or null"
                  }}
                ],
                "interests": [
                  {{
                    "name": "string",
                    "type": "string or null"
                  }}
                ],
                "activity": [
                  {{
                    "type": "string",
                    "title": "string",
                    "date": "string or null"
                  }}
                ],
                "connection_count": "string or null"
              }}
            }}

            IMPORTANT INSTRUCTIONS:
            1. Return ONLY valid JSON in the exact structure above
            2. Do not include any text before or after the JSON
            3. Extract all visible information from the LinkedIn profile screenshot
            4. If information is not visible, use null for strings, [] for arrays, or 0 for numbers
            5. For experience, education, skills, etc., include ALL items you can see in the screenshot
            6. For endorsements count, try to extract the number if visible, otherwise use 0
            7. For duration fields, use formats like "Jan 2020 - Present" or "2018 - 2022"
            8. Be thorough and extract every piece of information visible in the screenshot
            """
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{base64_image}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=4000,
                temperature=0.1
            )
            
            content = response.choices[0].message.content
            
            try:
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                
                if start_idx != -1 and end_idx != 0:
                    json_str = content[start_idx:end_idx]
                    extracted_data = json.loads(json_str)
                else:
                    extracted_data = {
                        "raw_response": content,
                        "extraction_status": "manual_parsing_required"
                    }
                    
            except json.JSONDecodeError:
                extracted_data = {
                    "raw_response": content,
                    "extraction_status": "json_parsing_failed"
                }
            
            logger.info("OpenAI analysis completed")
            return extracted_data
            
        except Exception as e:
            logger.error(f"Error analyzing screenshot with OpenAI: {str(e)}")
            raise
    
    async def extract_data(self, url: str, description: str = "Extract all available information") -> Dict[str, Any]:
        """Main method to extract data from LinkedIn URL"""
        try:
            logger.info(f"Starting extraction for URL: {url}")
            
            if self.page is None:
                await self.setup_browser()
            
            screenshot_path = await self.take_screenshot(url)
            
            extracted_data = await self.analyze_screenshot_with_openai(screenshot_path, description)
            
            extracted_data["metadata"] = {
                "source_url": url,
                "screenshot_path": screenshot_path,
                "extraction_timestamp": asyncio.get_event_loop().time()
            }
            
            logger.info("Data extraction completed successfully")
            return extracted_data
            
        except Exception as e:
            logger.error(f"Error in data extraction: {str(e)}")
            raise
    
    async def close_browser(self):
        """Close the browser session"""
        try:
            if self.browser_context:
                await self.browser_context.close()
                self.browser_context = None
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
            logger.info("Browser session closed")
        except Exception as e:
            logger.error(f"Error closing browser: {str(e)}") 