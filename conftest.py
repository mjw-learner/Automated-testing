"""
pytest-playwright 浏览器启动配置
==============================
解决 Chromium 在无独立 GPU / 远程桌面环境下启动后黑屏的问题：
注入软件渲染启动参数，强制 Chromium 使用 SwiftShader 软件渲染。

仅配置浏览器启动参数，不修改任何测试业务代码与元素定位逻辑。
"""
import pytest


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    return {
        **browser_type_launch_args,
        "args": [
            "--disable-gpu",
            "--disable-gpu-compositing",
            "--disable-features=UseGpuForLayout,UseGpuForPaint",
            "--use-angle=swiftshader",
            "--use-gl=angle",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--start-maximized",
        ],
    }
