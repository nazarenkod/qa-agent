from app.tools.test_runner import build_testng_xml, parse_testng_results

SAMPLE_RESULTS = """<?xml version="1.0" encoding="UTF-8"?>
<testng-results ignored="0" total="3" passed="1" failed="1" skipped="1">
  <suite name="qa-agent-run">
    <test name="qa-agent-test">
      <class name="com.example.tests.LoginTest">
        <test-method status="PASS" name="successfulLogin" duration-ms="4200"
                     signature="successfulLogin()[pri:0]" class="com.example.tests.LoginTest"/>
        <test-method status="FAIL" name="wrongPassword" duration-ms="9100"
                     signature="wrongPassword()[pri:0]" class="com.example.tests.LoginTest">
          <exception class="org.openqa.selenium.NoSuchElementException">
            <message><![CDATA[Element 'error_banner' not found]]></message>
            <full-stacktrace><![CDATA[org.openqa.selenium.NoSuchElementException: Element 'error_banner' not found
    at com.example.pages.LoginPage.errorBanner(LoginPage.kt:42)
    at com.example.tests.LoginTest.wrongPassword(LoginTest.kt:31)]]></full-stacktrace>
          </exception>
        </test-method>
        <test-method status="SKIP" name="biometricLogin" duration-ms="0"
                     signature="biometricLogin()[pri:0]" class="com.example.tests.LoginTest"/>
        <test-method status="PASS" name="setUp" is-config="true" duration-ms="100"
                     signature="setUp()[pri:0]" class="com.example.tests.LoginTest"/>
      </class>
    </test>
  </suite>
</testng-results>
"""


def test_parse_results_summary_and_failure_details():
    parsed = parse_testng_results(SAMPLE_RESULTS)
    assert parsed["summary"] == {"total": 3, "passed": 1, "failed": 1, "skipped": 1}
    # конфигурационные методы (setUp) не попадают в список
    assert len(parsed["tests"]) == 3

    failed = next(t for t in parsed["tests"] if t["status"] == "FAIL")
    assert failed["name"] == "wrongPassword"
    assert failed["exception"]["class"] == "org.openqa.selenium.NoSuchElementException"
    assert "error_banner" in failed["exception"]["message"]
    assert "LoginPage.kt:42" in failed["exception"]["stacktrace"]


def test_build_testng_xml_classes_only():
    xml = build_testng_xml(["com.example.tests.LoginTest"])
    assert '<class name="com.example.tests.LoginTest"/>' in xml
    assert "<suite" in xml


def test_build_testng_xml_with_methods():
    xml = build_testng_xml(
        ["com.example.tests.LoginTest"],
        methods={"com.example.tests.LoginTest": ["wrongPassword"]},
    )
    assert '<include name="wrongPassword"/>' in xml
