import {
  normalizeSocialUrl,
  type SocialEmbed,
  type SocialOptions,
} from "./socialPolicy";
import { socialDocument } from "./socialDocument";

const PROVIDER_LABELS = {
  x: "X",
  facebook: "Facebook",
  instagram: "Instagram",
  tiktok: "TikTok",
} as const;
const PROVIDER_MIN_WIDTH = {
  x: 250,
  facebook: 350,
  instagram: 326,
  tiktok: 325,
} as const;

/** Common display-only renderer. SDKs are disposed with this frame, never serialized. */
function socialSurface(embed: SocialEmbed) {
  const dom = document.createElement("div");
  dom.className = "jw-social-surface";
  const viewport = document.createElement("div");
  viewport.className = "jw-social-viewport";
  const status = document.createElement("p");
  status.className = "jw-social-status";
  status.setAttribute("role", "status");
  const english = window.G7Core?.locale?.current?.() === "en";
  const label = PROVIDER_LABELS[embed.provider];
  const original = document.createElement("a");
  original.href = embed.url;
  original.target = "_blank";
  original.rel = "noopener noreferrer";
  original.textContent = `${label} · ${english ? "Open original" : "원문 열기"}`;
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = `${label} ${english ? "Load post" : "게시물 불러오기"}`;
  const footer = document.createElement("div");
  footer.className = "jw-social-footer";
  footer.append(original, button);
  dom.append(viewport, status, footer);

  return { dom, viewport, status, english, label, original, button, footer };
}

export function createSocialPlayer(
  url: string,
  provider: string,
  options: SocialOptions,
) {
  const embed = normalizeSocialUrl(url);
  if (!embed || embed.provider !== provider || !options[embed.provider])
    return null;
  return new SocialPlayer(embed, options);
}

class SocialPlayer {
  private readonly ui: ReturnType<typeof socialSurface>;
  private frame: HTMLIFrameElement | null = null;
  private channel = "";
  private timer: ReturnType<typeof setTimeout> | undefined;
  private disposed = false;
  private height = 0;
  private width = 550;
  private readonly resize: ResizeObserver;
  constructor(
    private readonly embed: SocialEmbed,
    options: SocialOptions,
  ) {
    this.ui = socialSurface(embed);
    window.addEventListener("message", this.message);
    this.resize = new ResizeObserver(this.size);
    this.resize.observe(this.ui.dom);
    this.ui.button.addEventListener("click", this.load);
    if (options.loadMode === "immediate")
      queueMicrotask(() => {
        if (!this.disposed) this.load();
      });
    else {
      this.ui.dom.dataset.state = "idle";
      this.ui.status.textContent = this.ui.english
        ? "Loading connects to the external provider."
        : "불러오면 외부 제공자에 연결됩니다.";
    }
  }
  get dom() {
    return this.ui.dom;
  }
  private clear = () => {
    clearTimeout(this.timer);
    this.frame?.remove();
    this.frame = null;
    this.ui.viewport.style.height = "0px";
  };
  private failure = () => {
    this.clear();
    this.ui.dom.dataset.state = "error";
    this.ui.status.textContent = this.ui.english
      ? "Unable to load this public post. It may be private, deleted, or blocked. Open the original or retry."
      : "게시물을 불러오지 못했습니다. 비공개·삭제·연결 차단 여부는 원문에서 확인해 주세요.";
    this.ui.button.hidden = false;
    this.ui.button.textContent = this.ui.english ? "Retry" : "다시 시도";
  };
  private size = () => {
    if (!this.frame) return;
    const scale = Math.min(
      1,
      (this.ui.dom.clientWidth || this.width) / this.width,
    );
    this.frame.style.transform = `scale(${scale})`;
    this.ui.viewport.style.height = `${Math.ceil(this.height * scale)}px`;
  };
  private load = () => {
    if (this.disposed) return;
    this.clear();
    this.ui.dom.dataset.state = "loading";
    this.ui.button.hidden = true;
    this.ui.status.textContent = `${this.ui.label} ${this.ui.english ? "Loading post…" : "게시물 불러오는 중…"}`;
    const token = new Uint32Array(4);
    crypto.getRandomValues(token);
    this.channel = [...token]
      .map((n) => n.toString(16).padStart(8, "0"))
      .join("");
    this.width = Math.min(
      550,
      Math.max(
        PROVIDER_MIN_WIDTH[this.embed.provider],
        this.ui.dom.clientWidth || 550,
      ),
    );
    this.frame = document.createElement("iframe");
    this.frame.title = `${this.ui.label} ${this.ui.english ? "post" : "게시물"}`;
    this.frame.className = "jw-social-frame";
    this.frame.width = String(this.width);
    this.frame.height = "0";
    this.frame.referrerPolicy = "strict-origin-when-cross-origin";
    this.frame.allow = "fullscreen; encrypted-media; picture-in-picture";
    this.frame.srcdoc = socialDocument(
      this.embed,
      this.channel,
      this.channel,
      this.width,
    );
    this.ui.viewport.append(this.frame);
    this.timer = setTimeout(this.failure, 20000);
  };
  private message = (event: MessageEvent) => {
    if (
      !this.frame ||
      event.source !== this.frame.contentWindow ||
      event.origin !== window.location.origin ||
      event.data?.channel !== this.channel
    )
      return;
    if (event.data.state === "error") return this.failure();
    if (
      event.data.state !== "rendered" ||
      typeof event.data.height !== "number" ||
      !Number.isFinite(event.data.height) ||
      event.data.height < 50 ||
      event.data.height > 20000
    )
      return;
    clearTimeout(this.timer);
    this.height = event.data.height;
    this.frame.height = String(this.height);
    this.size();
    this.ui.dom.dataset.state = "rendered";
    // Provider HTML can contain a privacy/login error. Do not call iframe creation a successful post fetch.
    this.ui.status.textContent = this.ui.english
      ? "If the provider cannot display this post, open the original."
      : "제공자 화면에서 게시물을 볼 수 없으면 원문을 확인해 주세요.";
  };
  destroy() {
    this.disposed = true;
    this.clear();
    this.resize.disconnect();
    window.removeEventListener("message", this.message);
  }
}
