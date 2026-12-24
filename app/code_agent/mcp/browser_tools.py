import time

from mcp.server.fastmcp import FastMCP
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

mcp = FastMCP()

@mcp.tool(description="search query word in baidu")
def search_in_google(query:str) -> str:
    # 1. 配置 Chrome 选项
    options = uc.ChromeOptions()
    options.binary_location = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    # 禁用自动化控制特征
    options.add_argument("--disable-blink-features=AutomationControlled")
    # 伪装真实的 User-Agent (根据你的浏览器版本可调整)
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")

    # 2. 启动反检测驱动 (注意：如果你有代理，请在这里加上 --proxy-server 参数)
    # 比如：options.add_argument('--proxy-server=http://127.0.0.1:7890')
    driver = uc.Chrome(options=options, version_main=158)
    try:

        # 3. 访问 Google
        driver.get("https://www.google.com/")

        # 4. 等待搜索框加载
        wait = WebDriverWait(driver, 10)
        # Google 搜索框的 name 通常为 "q"
        text_box = wait.until(EC.presence_of_element_located((By.NAME, "q")))

        # 5. 模拟真人输入（不用瞬间 send_keys，而是稍微延迟）
        text_box.click()
        time.sleep(0.5)
        text_box.send_keys(query)

        # 6. 点击搜索按钮或直接回车
        try:
            # Google 搜索按钮的 name 通常是 "btnK"
            submit_button = driver.find_element(By.NAME, "btnK")
            submit_button.click()
            print("已点击搜索按钮")
        except Exception:
            # 如果按钮被隐藏找不到，直接用回车键搜索
            text_box.send_keys("\n")
            print("未找到按钮，已模拟回车搜索")

        wait.until(EC.title_contains(query[:10]))
        # 7. 等待搜索结果加载 (Google 结果标题在 h3 标签里)
        print("等待搜索结果...")
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

        # 提取并打印前三条结果
        # results = driver.find_elements(By.CSS_SELECTOR, "h3")
        # print("\n--- 搜索结果 ---")
        # for i, res in enumerate(results[:3], 1):
        #     print(f"{i}. {res.text}")
        page_content = driver.find_element(By.TAG_NAME, "body")
        print(page_content.text)

        # 8. 停留几秒查看结果
        time.sleep(5)

        return page_content.get_attribute("innerHTML")

    except Exception as e:
        print(e)
    finally:
        driver.quit()

if __name__ == '__main__':

    # mcp.run(transport="stdio")

    res = search_in_google("西安的天气")
    print("8"*80)
    print(res)
