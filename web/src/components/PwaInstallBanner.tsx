import { useEffect, useState } from 'react';
import { Download, Share, Smartphone, X } from 'lucide-react';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

const DISMISS_KEY = 'quant_pwa_banner_dismissed_v1';

function isStandaloneMode(): boolean {
  if (typeof window === 'undefined') return false;
  const nav = window.navigator as Navigator & { standalone?: boolean };
  return Boolean(
    window.matchMedia('(display-mode: standalone)').matches ||
      nav.standalone === true,
  );
}

function isIosSafari(): boolean {
  if (typeof window === 'undefined') return false;
  const ua = window.navigator.userAgent || '';
  const isIOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  return isIOS && !isStandaloneMode();
}

export function usePwaInstall() {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [installed, setInstalled] = useState<boolean>(() => isStandaloneMode());
  const [iosDevice] = useState<boolean>(() => isIosSafari());
  const [showIosGuide, setShowIosGuide] = useState(false);
  const [bannerDismissed, setBannerDismissed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(DISMISS_KEY) === '1';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    };
    const onAppInstalled = () => {
      setInstalled(true);
      setDeferredPrompt(null);
    };
    window.addEventListener('beforeinstallprompt', onBeforeInstall);
    window.addEventListener('appinstalled', onAppInstalled);
    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
      window.removeEventListener('appinstalled', onAppInstalled);
    };
  }, []);

  async function triggerInstall() {
    if (deferredPrompt) {
      await deferredPrompt.prompt();
      const choice = await deferredPrompt.userChoice;
      if (choice.outcome === 'accepted') {
        setInstalled(true);
      }
      setDeferredPrompt(null);
      return;
    }
    if (iosDevice) {
      setShowIosGuide(true);
    }
  }

  function dismissBanner() {
    setBannerDismissed(true);
    try {
      window.localStorage.setItem(DISMISS_KEY, '1');
    } catch {
      // ignore
    }
  }

  const canInstall = !installed && (Boolean(deferredPrompt) || iosDevice);
  const shouldShowBanner = canInstall && !bannerDismissed;

  return {
    installed,
    canInstall,
    iosDevice,
    shouldShowBanner,
    showIosGuide,
    setShowIosGuide,
    triggerInstall,
    dismissBanner,
  };
}

interface PwaInstallBannerProps {
  shouldShowBanner: boolean;
  iosDevice: boolean;
  showIosGuide: boolean;
  onCloseIosGuide: () => void;
  onInstall: () => void;
  onDismiss: () => void;
}

export function PwaInstallBanner({
  shouldShowBanner,
  iosDevice,
  showIosGuide,
  onCloseIosGuide,
  onInstall,
  onDismiss,
}: PwaInstallBannerProps) {
  return (
    <>
      {shouldShowBanner && (
        <div className="pwa-banner" role="region" aria-label="安装桌面或主屏幕应用">
          <div className="pwa-banner-main">
            <Smartphone size={16} className="text-brand" style={{ flexShrink: 0 }} />
            <div className="pwa-banner-text">
              <strong>安装 QuantLab 主屏幕应用</strong>
              <span>全屏无地址栏 · 离线秒开外壳 · 原生量化终端体感</span>
            </div>
          </div>
          <div className="pwa-banner-actions">
            <button type="button" className="btn btn-primary btn-sm" onClick={onInstall}>
              <Download size={13} />
              {iosDevice ? '添加指南' : '立即安装'}
            </button>
            <button
              type="button"
              className="btn-icon-ghost"
              onClick={onDismiss}
              aria-label="关闭安装提示"
            >
              <X size={15} />
            </button>
          </div>
        </div>
      )}

      {showIosGuide && (
        <div className="modal-backdrop modal-center" onClick={onCloseIosGuide}>
          <div className="ios-guide-sheet" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <div className="mono text-brand" style={{ fontWeight: 700, fontSize: 13 }}>
                PWA // 添加至 iPhone 主屏幕
              </div>
              <button type="button" className="btn-icon-ghost" onClick={onCloseIosGuide} aria-label="关闭">
                <X size={16} />
              </button>
            </div>
            <ol className="ios-guide-steps">
              <li>
                点击 Safari 浏览器底部的 <strong>分享按钮</strong>（<Share size={13} style={{ verticalAlign: 'middle' }} /> 向上箭头图标）。
              </li>
              <li>
                向下滑动菜单，点选 <strong>「添加到主屏幕」</strong>（Add to Home Screen）。
              </li>
              <li>
                点击右上角 <strong>「添加」</strong>，即可从桌面以独立全屏终端打开 <span className="mono">QuantLab</span>。
              </li>
            </ol>
            <button
              type="button"
              className="btn btn-primary"
              style={{ width: '100%', minHeight: 44, marginTop: 12 }}
              onClick={onCloseIosGuide}
            >
              知道了
            </button>
          </div>
        </div>
      )}
    </>
  );
}
