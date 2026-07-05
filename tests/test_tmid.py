from app.tools.tmid import extract_tmids

KOTLIN_SOURCE = '''
package com.example.tests

import org.testng.annotations.Test

class LoginTest : BaseTest() {

    @Tmid("TMS-1001")
    @Test
    fun successfulLogin() {
        loginPage.open()
    }

    @Test(description = "tmid: TMS-1002")
    fun wrongPassword() {
        loginPage.open()
    }

    // tmid = "tms-1003"
    @Test
    fun `biometric login`() {
        loginPage.open()
    }
}
'''


def test_extract_tmids_various_forms():
    entries = extract_tmids(KOTLIN_SOURCE)
    tmids = {e["tmid"] for e in entries}
    assert tmids == {"TMS-1001", "TMS-1002", "TMS-1003"}


def test_extract_binds_class_and_method():
    entries = extract_tmids(KOTLIN_SOURCE)
    by_id = {e["tmid"]: e for e in entries}
    assert by_id["TMS-1001"]["class"] == "LoginTest"
    assert by_id["TMS-1001"]["method"] == "successfulLogin"
    assert by_id["TMS-1002"]["method"] == "wrongPassword"
    assert by_id["TMS-1003"]["method"] == "biometric login"


def test_no_tmids():
    assert extract_tmids("class Foo { fun bar() {} }") == []
