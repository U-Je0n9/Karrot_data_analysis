import time
import os
import urllib.parse
import pandas as pd

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

def wait_for_more_button(driver, timeout=3):
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "div[data-gtm='search_show_more_articles'] button")
            )
        )
        print("🎯 더보기 버튼 발견!")
        return True
    except TimeoutException:
        print("❌ 더보기 버튼 없음")
        return False


def click_more_button(driver, max_clicks=10):
    click_count = 0
    while click_count < max_clicks:
        try:
            btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, "div[data-gtm='search_show_more_articles'] button")
                )
            )
            driver.execute_script("arguments[0].click();", btn)
            click_count += 1
            print(f"✅ 더보기 클릭 ({click_count}/{max_clicks})")
            time.sleep(2)
        except (TimeoutException, NoSuchElementException):
            print("🛑 더보기 버튼 클릭 불가 또는 없음")
            break
    print(f"🔚 총 클릭 횟수: {click_count}회")

def set_region(driver, region_name):
    print("📍 지역 설정 시도 중...")

    try:
        # 위치 버튼 대기 및 클릭
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "button[data-gtm='gnb_location']"))
        )
        location_button = driver.find_element(By.CSS_SELECTOR, "button[data-gtm='gnb_location']")
        driver.execute_script("arguments[0].click();", location_button)
        print("✅ 위치 버튼 클릭 완료")
        time.sleep(2)  # 클릭 후 레이어 로딩 대기

        # 🔥 팝업이 뜨는 걸 확실히 기다리기
        # 지역 입력창 찾기
        input_box = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='지역이나 동네로 검색하기']"))
        )

        input_box.clear()
        input_box.send_keys(region_name)  # 예: '영통동'
        time.sleep(1.5)  # 자동완성 반영될 시간 기다리기
        input_box.send_keys(Keys.DOWN)
        input_box.send_keys(Keys.ENTER)
        print(f"🔍 지역명 입력 완료: {region_name}")
        time.sleep(2.5)

        # pointer-events 해제 (보호용)
        driver.execute_script("document.body.style.pointerEvents = 'auto'")

        # 자동완성 항목 중 'region_name' 포함된 a 태그 클릭
        area_xpath = f"//ul[contains(@class, 'area_list')]//a[contains(., '{region_name}')]"

        # 지역 리스트 중 첫 번째 <a> 태그 클릭 시도 (가장 확실한 방법)
        try:
            # a 태그의 부모 li를 직접 선택
            area_link = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "li._15uzs9g9 a"))
            )

            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", area_link)
            time.sleep(0.5)

            actions = ActionChains(driver)
            actions.move_to_element(area_link).pause(0.3).click().perform()
            print("✅ 자동완성 항목 (li) 클릭 성공!")

        except Exception as e:
            print("❌ 자동완성 항목 클릭 실패:", e)

    except Exception as e:
        print("❌ 지역 설정 실패:", e)


def crawl_carrots(search_term="에어팟프로1", region_name="수원 영통동", max_clicks=10):
    start_time = time.time()

    # Chrome 세팅
    chrome_options = Options()
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--headless=new") 
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("window-size=1200,800")
    chrome_options.add_argument("start-maximized")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.5735.90 Safari/537.36")

    service = Service("/usr/local/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=chrome_options)

    # ✅ 1. 검색 결과 페이지로 직접 접속
    encoded_search = urllib.parse.quote(search_term)
    search_url = f"https://www.daangn.com/search/{encoded_search}"
    print(f"🌐 접속 URL: {search_url}")
    driver.get(search_url)
    time.sleep(2)

    # ✅ 2. 검색 페이지에서 지역 설정 수행
    set_region(driver, region_name)

    # ✅ 3. "더보기" 버튼 클릭
    if wait_for_more_button(driver):
        click_more_button(driver, max_clicks)

    # ✅ 4. 게시글 정보 크롤링
    data = []
    titles = driver.find_elements(By.CSS_SELECTOR, "span.lm809sh")
    for title_elem in titles:
        try:
            card = title_elem.find_element(By.XPATH, "./../../..")
            title = title_elem.text.strip()
            price = card.find_element(By.CSS_SELECTOR, "span.lm809si").text.strip()
            region = card.find_element(By.CSS_SELECTOR, "span.lm809sj").text.strip()
            time_info = card.find_element(By.TAG_NAME, "time").text.strip()
            sold = "판매완료" in card.text
            data.append([title, price, region, time_info, sold])
        except Exception:
            continue

    driver.quit()

    # ✅ 5. 저장
    os.makedirs("../data/raw", exist_ok=True)
    filename = f"../data/raw/{region_name}_{search_term}_dangn.csv"
    df = pd.DataFrame(data, columns=["제목", "가격", "지역", "시간", "판매완료여부"])
    df.to_csv(filename, index=False, encoding="utf-8-sig")

    print(f"✅ 저장 완료: {filename} ({len(df)}건)")
    print(f"⏱️ 소요 시간: {time.time() - start_time:.2f}초")



if __name__ == "__main__":
    search = "에어팟프로1"

    # 행정동 목록 불러오기
    region_df = pd.read_csv("/home/ujeong/workspace/term01/data/filtered_result_sorted.csv")
    region_list = region_df["행정동_코드_명"].dropna().unique()

    all_data = []
    i = 0 
    for region in region_list:
        i +=1
        print(f"\n📍 {i}/425 {region} 지역 크롤링 중...")
        try:
            start_time = time.time()

            # Chrome 세팅
            chrome_options = Options()
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--headless=new") 
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("window-size=1200,800")
            chrome_options.add_argument("start-maximized")
            chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.5735.90 Safari/537.36")

            service = Service("/usr/local/bin/chromedriver")
            driver = webdriver.Chrome(service=service, options=chrome_options)

            # 검색 페이지 이동
            encoded_search = urllib.parse.quote(search)
            search_url = f"https://www.daangn.com/search/{encoded_search}"
            driver.get(search_url)
            time.sleep(2)

            # 지역 설정
            set_region(driver, region)

            # 더보기 클릭
            if wait_for_more_button(driver):
                click_more_button(driver, max_clicks=3)

            # 게시글 수집
            titles = driver.find_elements(By.CSS_SELECTOR, "span.lm809sh")
            for title_elem in titles:
                try:
                    card = title_elem.find_element(By.XPATH, "./../../..")
                    title = title_elem.text.strip()
                    price = card.find_element(By.CSS_SELECTOR, "span.lm809si").text.strip()
                    post_region = card.find_element(By.CSS_SELECTOR, "span.lm809sj").text.strip()
                    time_info = card.find_element(By.TAG_NAME, "time").text.strip()
                    sold = "판매완료" in card.text
                    all_data.append([region, title, price, post_region, time_info, sold])
                except Exception:
                    continue

            driver.quit()
            print(f"✅ {region} 완료 ({time.time() - start_time:.2f}초)")

        except Exception as e:
            print(f"❌ {region} 지역 크롤링 실패:", e)

    # 전체 결과 저장
    os.makedirs("../data/raw", exist_ok=True)
    final_df = pd.DataFrame(all_data, columns=["행정동", "제목", "가격", "지역", "시간", "판매완료여부"])
    save_path = f"../data/raw/전체_{search}_결과통합.csv"
    final_df.to_csv(save_path, index=False, encoding="utf-8-sig")
    print(f"\n✅ 전체 크롤링 완료! 총 {len(final_df)}건 저장됨.")
    print(f"📁 저장 위치: {save_path}")
