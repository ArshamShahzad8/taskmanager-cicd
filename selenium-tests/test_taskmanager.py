"""Selenium functional tests for the Task Manager web application.

Run inside the selenium-tests Docker container:
    pytest -v --junitxml=/reports/report.xml
"""
import os
import time
import uuid

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("APP_URL", "http://localhost:5000")


@pytest.fixture(scope="module")
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")
    if os.environ.get("CHROME_BIN"):
        options.binary_location = os.environ["CHROME_BIN"]
    service = Service(os.environ.get("CHROMEDRIVER_PATH", "/usr/bin/chromedriver"))
    drv = webdriver.Chrome(service=service, options=options)
    drv.implicitly_wait(5)
    yield drv
    drv.quit()


def add_task(driver, title):
    driver.get(BASE_URL)
    box = driver.find_element(By.ID, "task-input")
    box.clear()
    box.send_keys(title)
    driver.find_element(By.ID, "add-button").click()
    WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "task-list"))
    )


def task_titles(driver):
    return [e.text for e in driver.find_elements(By.CLASS_NAME, "task-title")]


def test_homepage_loads(driver):
    """TC1: Home page opens with the correct title, heading and add form."""
    driver.get(BASE_URL)
    assert "Task Manager" in driver.title
    assert driver.find_element(By.ID, "page-heading").text == "Task Manager"
    assert driver.find_element(By.ID, "task-input").is_displayed()
    assert driver.find_element(By.ID, "add-button").is_displayed()


def test_add_task(driver):
    """TC2: A new task is saved to the database and shown in the list."""
    title = f"Selenium task {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    assert title in task_titles(driver)


def test_task_persists_after_reload(driver):
    """TC3: Added task is read back from MySQL after a page reload."""
    title = f"Persistent task {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    driver.refresh()
    assert title in task_titles(driver)


def test_mark_task_done(driver):
    """TC4: Clicking Done marks the task as completed."""
    title = f"Done task {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    item = driver.find_element(
        By.XPATH, f"//li[span[text()='{title}']]"
    )
    item.find_element(By.CLASS_NAME, "toggle-button").click()
    item = driver.find_element(By.XPATH, f"//li[span[text()='{title}']]")
    assert "done" in item.get_attribute("class")


def test_delete_task(driver):
    """TC5: Clicking Delete removes the task from the list."""
    title = f"Delete task {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    assert title in task_titles(driver)
    item = driver.find_element(By.XPATH, f"//li[span[text()='{title}']]")
    item.find_element(By.CLASS_NAME, "delete-button").click()
    time.sleep(1)
    assert title not in task_titles(driver)
