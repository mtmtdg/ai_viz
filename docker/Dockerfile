# 基于Python 3.13 slim镜像
FROM python:3.13-slim

# 设置工作目录
WORKDIR /workspace

# 安装系统依赖和中文字体
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    fonts-wqy-zenhei \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# 安装Python依赖(最新版本)
RUN pip install --no-cache-dir \
    pandas \
    numpy \
    matplotlib \
    seaborn \
    plotly

# 配置matplotlib使用中文字体
ENV MPLCONFIGDIR=/tmp/matplotlib
RUN mkdir -p /root/.config/matplotlib && \
    echo "font.sans-serif: WenQuanYi Zen Hei" > /root/.config/matplotlib/matplotlibrc && \
    echo "axes.unicode_minus: False" >> /root/.config/matplotlib/matplotlibrc

# 默认命令(由docker run覆盖)
CMD ["python"]
