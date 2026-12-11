/** 统一的后端基址。
 * 以前网页端写死 127.0.0.1:8000：手机/局域网打开 http://172.20.10.3:3000 时，
 * 浏览器会去连手机自己的 8000 端口，导致数据看起来「三端不通」。
 * 这里在页面来自局域网时自动把请求指向页面所在主机的 8000 端口。
 */
export function apiBase(): string {
  const configured = (process.env.NEXT_PUBLIC_API_BASE_URL || "").trim().replace(/\/$/, "");
  if (typeof window === "undefined") return configured || "http://127.0.0.1:8000";
  const host = window.location.hostname;
  const isLocal = host === "localhost" || host === "127.0.0.1" || host === "::1" || host === "[::1]";
  const localBackend = /^(https?:\/\/)?(localhost|127\.0\.0\.1)(:\d+)?$/i.test(configured);
  if (configured && (isLocal || !localBackend)) return configured;
  return isLocal ? "http://127.0.0.1:8000" : `http://${host}:8000`;
}
