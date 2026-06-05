import { FormEvent, useState } from "react";
import { useAuth } from "../../contexts/AuthContext";
import { Button } from "../ui/Button";
import { BotIcon, SparkIcon } from "../ui/Icons";

export function AuthPage() {
  const { authError, setAuthError, loginUser, bootstrapUser } = useAuth();
  const [authUsername, setAuthUsername] = useState("admin");
  const [authPassword, setAuthPassword] = useState("admin123456");
  const [authMode, setAuthMode] = useState<"login" | "bootstrap">("login");
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setAuthError("");
    setSubmitting(true);
    try {
      if (authMode === "login") {
        await loginUser(authUsername, authPassword);
      } else {
        await bootstrapUser(authUsername, authPassword);
      }
    } catch (err) {
      setAuthError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-page__bg" aria-hidden="true" />
      <div className="auth-card">
        <div className="auth-card__brand">
          <div className="auth-card__logo">
            <BotIcon />
          </div>
          <div>
            <h1>客服智能体</h1>
            <p>基于 RAG 的企业级智能客服平台</p>
          </div>
        </div>

        <div className="tab-group">
          <button
            type="button"
            className={authMode === "login" ? "tab tab--active" : "tab"}
            onClick={() => setAuthMode("login")}
          >
            登录
          </button>
          <button
            type="button"
            className={authMode === "bootstrap" ? "tab tab--active" : "tab"}
            onClick={() => setAuthMode("bootstrap")}
          >
            初始化管理员
          </button>
        </div>

        <form onSubmit={onSubmit} className="auth-form">
          <label className="field">
            <span>用户名</span>
            <input value={authUsername} onChange={(e) => setAuthUsername(e.target.value)} placeholder="请输入用户名" />
          </label>
          <label className="field">
            <span>密码</span>
            <input
              type="password"
              value={authPassword}
              onChange={(e) => setAuthPassword(e.target.value)}
              placeholder="请输入密码"
            />
          </label>
          <Button type="submit" variant="primary" className="auth-form__submit" disabled={submitting}>
            {submitting ? "处理中..." : authMode === "login" ? "登录" : "创建管理员并登录"}
          </Button>
          {authError ? <p className="alert alert--error">{authError}</p> : null}
        </form>

        <div className="auth-card__features">
          <div className="feature-chip">
            <SparkIcon />
            <span>RAG 知识检索</span>
          </div>
          <div className="feature-chip">
            <BotIcon />
            <span>流式对话</span>
          </div>
          <div className="feature-chip">
            <SparkIcon />
            <span>RBAC 权限</span>
          </div>
        </div>
      </div>
    </div>
  );
}
