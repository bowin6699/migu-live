# migu-live

咪咕直播 `403 / error code: 1034` 的修复方案。一个单文件 Python 脚本，跑在 NAS 或任意常开设备上，家里所有播放器就都能看。

不用 Docker，不用装依赖，只用 Python 标准库，内存约 10 MB。

## 这个源从哪来

频道清单、以及「heidong 域名已经挂了」这条关键线索，都来自
[YanG-1989/m3u](https://github.com/YanG-1989/m3u) 作者 YanG 维护的
[`Migu.m3u`](https://raw.githubusercontent.com/YanG-1989/m3u/refs/heads/main/Migu.m3u)。

没有那份源就没有这个项目，原始清单和问题定位都是他的功劳。

我做的事只有一件：他 `hosts.txt` 里的办法只能在手机上用，我把它做成了任何设备都能用的中转服务。

## 为什么播不了

m3u 里的地址会 302 跳转到：

```
http://heidong.cdn.cmvideo.cn:80/000000001000/<频道ID>/index.m3u8?...&AuthInfo=<签名>
```

`heidong.cdn.cmvideo.cn` 已经停服，全网 DNS 都指向黑洞地址 `1.1.1.2`，所以连上去只有 403。换播放器、换网络都没用。

## 怎么改

**同一个文件，换一个还能用的 CDN 域名：**

```
heidong.cdn.cmvideo.cn  →  cache.ott.fifalive.itv.cmvideo.cn
路径和 AuthInfo 一个字符都不改
```

换完播放列表和分片都是 200。

但 `AuthInfo` 带时间戳、几分钟就失效，所以没法做成一个固定的 m3u 发出去，必须每次播放时现场取 302、现场换域名 —— 这就是这个脚本干的事。

## 为什么改 hosts 不管用

DNS 只能决定「去哪个 IP」，改不了 HTTP 里的 `Host` 头。就算把 `heidong` 钉到一个能用的 IP，请求里的 Host 还是 `heidong.cdn.cmvideo.cn`，CDN 照样 403。

所以必须要有一层能改写 Host 的东西。手机上用 QX / Surge 可以，但电视、投影装不了证书；放在 NAS 上就谁都能用。

## 用法

把 `migu_proxy.py` 和 `Migu-orig.m3u` 放在**同一个目录**，然后：

```bash
# 有 systemd（飞牛 / Ubuntu / Debian / TrueNAS）
sudo bash install.sh 8899

# 没有 systemd（群晖 DSM7 任务计划里填这行）
cd /path/to/migu-live && nohup python3 migu_proxy.py 8899 > migu.log 2>&1 &
```

播放器里填：

```
http://你的设备IP:8899/migu.m3u
```

任何支持 m3u 的播放器都行 —— APTV、TiviMate、VsTV、VLC 都可以。

共 42 个频道：睛彩广场舞 / 青少 / 竞技 / 篮球，咪咕直播 1–36，咪咕直播 4K-1、4K-2。不含 CCTV-5，要央视频道请另配一份央视源。

## 几个注意的

1. **配好要彻底重启播放器**，很多播放器启动时就把列表读进内存了，改地址也不重拉。
2. **`Migu-orig.m3u` 必须和脚本同目录**，否则启动直接报错。
3. **端口被占用**就换一个：`sudo bash install.sh 9000`。
4. **停服务别用 `pkill -f migu_proxy.py`**，会把你自己的 shell 一起杀掉，用 `systemctl stop migu-proxy`。
5. **跨运营商可能慢**，源是移动 CDN。已实测不绑 IP、不绑运营商，能不能通是确定的，快不快看当地互联。
6. **老设备播 4K 会卡**，1 GB 内存 + 2.4G Wi-Fi 是硬上限，换 1080p 就好。

## 技术细节

| 路由 | 作用 |
|---|---|
| `/migu.m3u` | 返回频道列表 |
| `/play/<频道ID>.m3u8` | 现场取 302 → 换域名 → 返回播放列表 |
| `/play/<分片名>.ts` | 从 CDN 拉分片，256 KB 分块边收边转 |

列表里的地址不写死 IP，从请求头 `Host` 自动生成，换 IP、换端口、绑域名都不用改代码。

转发一路 1080p 大约 CPU 1%~3%。如果放到公网给很多人用，建议改成「只发列表 + 客户端直连 CDN」，否则带宽费很高。

## ☕ 觉得有用？

可以请我喝一杯蜜雪冰城 🙏

<table>
  <tr>
    <td align="center"><img src="assets/wechat-qr.jpg" width="200" alt="微信"><br><sub>微信</sub></td>
    <td align="center"><img src="assets/alipay-qr.webp" width="200" alt="支付宝"><br><sub>支付宝</sub></td>
  </tr>
</table>

## 免责声明

仅供学习研究和个人自用，不提供、不存储、不分发任何音视频内容。内容版权归原权利人所有，请在符合当地法律法规的前提下使用。

## License

代码采用 [MIT](LICENSE)。`Migu-orig.m3u` 的频道清单版权归原作者 YanG 所有。
