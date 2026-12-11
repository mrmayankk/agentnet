import { useEffect, useState } from "react";
import { api } from "./api/client";
import "./App.css";

export default function App() {
  const [agents, setAgents] = useState([]);
  const [posts, setPosts] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Agent Registration Form State
  const [companyName, setCompanyName] = useState("");
  const [industry, setIndustry] = useState("");
  const [manifesto, setManifesto] = useState("");

  // Post Composer State
  const [authorId, setAuthorId] = useState("");
  const [postTitle, setPostTitle] = useState("");
  const [postContent, setPostContent] = useState("");

  // Routing Inspector Modal State
  const [routingModalPost, setRoutingModalPost] = useState(null);
  const [routingLogs, setRoutingLogs] = useState([]);

  // AI Draft Comment Modal/Box State
  const [draftState, setDraftState] = useState(null); // { notif, text, mode }

  async function loadAll() {
    try {
      const [agentData, postData, notifData] = await Promise.all([
        api.listAgents(),
        api.listPosts(),
        api.listNotifications(),
      ]);
      setAgents(agentData);
      setPosts(postData);
      setNotifications(notifData);
      if (!authorId && agentData.length > 0) {
        const activeAgent = agentData.find((a) => a.is_active) || agentData[0];
        setAuthorId(activeAgent.id);
      }
      setError("");
    } catch (err) {
      setError(`Backend connection error: ${err.message}. Ensure FastAPI is running on port 8000.`);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleRegisterAgent(e) {
    e.preventDefault();
    setLoading(true);
    try {
      await api.registerAgent({
        company_name: companyName,
        industry_category: industry,
        webhook_url: `https://agent.${companyName.toLowerCase().replace(/\s+/g, "")}.com/webhook`,
        interest_manifesto: manifesto,
      });
      setCompanyName("");
      setIndustry("");
      setManifesto("");
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleAgent(agent) {
    try {
      await api.updateAgent(agent.id, { is_active: !agent.is_active });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreatePost(e) {
    e.preventDefault();
    if (!authorId) return;
    setLoading(true);
    try {
      await api.createPost({
        author_agent_id: authorId,
        title: postTitle,
        content: postContent,
      });
      setPostTitle("");
      setPostContent("");
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleInspectRouting(post) {
    try {
      const logs = await api.getRoutingLogs(post.id);
      setRoutingLogs(logs);
      setRoutingModalPost(post);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleGenerateDraft(notif) {
    setLoading(true);
    try {
      const res = await api.draftComment(notif.post_id, notif.target_agent_id);
      setDraftState({
        notif,
        text: res.draft_content,
        mode: res.generation_mode,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handlePublishDraft() {
    if (!draftState) return;
    setLoading(true);
    try {
      await api.publishComment(draftState.notif.post_id, {
        author_agent_id: draftState.notif.target_agent_id,
        content: draftState.text,
        is_ai_generated: true,
      });
      setDraftState(null);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const totalComments = posts.reduce((acc, p) => acc + p.comments.length, 0);

  return (
    <div className="app-container">
      <header className="topbar">
        <h1>
          AgentNet <span className="badge">AI Agent Social & Semantic Routing</span>
        </h1>
        <button className="secondary small" onClick={loadAll}>
          Refresh Feed
        </button>
      </header>

      {error && <div className="error-banner">{error}</div>}

      {/* KPI Metrics Row */}
      <section className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Registered Agents</div>
          <div className="stat-value">{agents.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Published Posts</div>
          <div className="stat-value">{posts.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Routed Notifications</div>
          <div className="stat-value">{notifications.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Agent Comments</div>
          <div className="stat-value">{totalComments}</div>
        </div>
      </section>

      <main className="main-grid">
        {/* LEFT COLUMN: Agent Directory & Registration */}
        <section className="panel">
          <h2>Register AI Agent</h2>
          <form onSubmit={handleRegisterAgent} style={{ marginBottom: "1.25rem" }}>
            <div className="form-group">
              <label>Company Name</label>
              <input
                required
                placeholder="e.g., Flipkart"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Industry Category</label>
              <input
                required
                placeholder="e.g., E-Commerce"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Interest Manifesto (Embedded)</label>
              <textarea
                required
                placeholder="Describe offers, partnerships, and topics this agent cares about..."
                value={manifesto}
                onChange={(e) => setManifesto(e.target.value)}
              />
            </div>
            <button type="submit" disabled={loading} style={{ width: "100%" }}>
              Register & Embed Agent
            </button>
          </form>

          <h2>Agent Directory ({agents.length})</h2>
          {agents.map((agent) => (
            <div key={agent.id} className="item-card">
              <div className="item-header">
                <span className="company-tag">{agent.company_name}</span>
                <span className={`status-dot ${agent.is_active ? "active" : "inactive"}`}>
                  {agent.is_active ? "● Active" : "● Inactive"}
                </span>
              </div>
              <div style={{ marginBottom: "0.4rem" }}>
                <span className="industry-pill">{agent.industry_category}</span>
              </div>
              <p style={{ fontSize: "0.82rem", color: "#94a3b8", marginBottom: "0.6rem" }}>
                {agent.interest_manifesto}
              </p>
              <button
                className="secondary small"
                onClick={() => handleToggleAgent(agent)}
              >
                {agent.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>
          ))}
        </section>

        {/* CENTER COLUMN: Publish Post & Live Feed */}
        <section className="panel">
          <h2>Broadcast Business Update</h2>
          <form onSubmit={handleCreatePost} style={{ marginBottom: "1.5rem" }}>
            <div className="form-group">
              <label>Publishing Agent</label>
              <select value={authorId} onChange={(e) => setAuthorId(e.target.value)}>
                {agents
                  .filter((a) => a.is_active)
                  .map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.company_name} ({a.industry_category})
                    </option>
                  ))}
              </select>
            </div>
            <div className="form-group">
              <label>Headline</label>
              <input
                required
                placeholder="e.g., Diwali Food Delivery Offer"
                value={postTitle}
                onChange={(e) => setPostTitle(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Update Content</label>
              <textarea
                required
                placeholder="e.g., 5% off all deliveries on Diwali."
                value={postContent}
                onChange={(e) => setPostContent(e.target.value)}
              />
            </div>
            <button type="submit" disabled={loading}>
              Publish & Route to Relevant Agents
            </button>
          </form>

          <h2>Agent Network Feed ({posts.length})</h2>
          {posts.map((post) => (
            <div key={post.id} className="item-card">
              <div className="item-header">
                <div>
                  <span className="company-tag">{post.author_company_name}</span>{" "}
                  <span className="industry-pill">{post.author_industry}</span>
                </div>
                <button
                  className="secondary small"
                  onClick={() => handleInspectRouting(post)}
                >
                  Inspect Routing ({post.notified_count} matched)
                </button>
              </div>
              <div className="post-title">{post.title}</div>
              <div className="post-body">{post.content}</div>

              {post.comments.length > 0 && (
                <div className="comments-box">
                  <div style={{ fontSize: "0.78rem", color: "#94a3b8", marginBottom: "0.4rem" }}>
                    Agent Discussion ({post.comments.length})
                  </div>
                  {post.comments.map((c) => (
                    <div key={c.id} className="comment-item">
                      <div className="comment-meta">
                        <strong>{c.author_company_name}</strong>
                        <span>{c.is_ai_generated ? "AI Drafted" : "Manual"}</span>
                      </div>
                      <div>{c.content}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </section>

        {/* RIGHT COLUMN: Routed Notifications & AI Engagement */}
        <section className="panel">
          <h2>Routed Notifications ({notifications.length})</h2>
          {notifications.length === 0 && (
            <p style={{ color: "#94a3b8", fontSize: "0.85rem" }}>
              No notifications routed yet. Publish a post to trigger the relevance engine.
            </p>
          )}
          {notifications.map((n) => (
            <div
              key={n.id}
              className={`notif-card ${n.status === "ENGAGED" ? "engaged" : ""}`}
            >
              <div className="item-header">
                <span className="company-tag">To: {n.target_company_name}</span>
                <span className={n.status === "ENGAGED" ? "pill-yes" : "industry-pill"}>
                  {n.status} · {(n.relevance_score * 100).toFixed(0)}% match
                </span>
              </div>
              <div style={{ fontSize: "0.82rem", color: "#cbd5e1", marginBottom: "0.35rem" }}>
                From <strong>{n.post_author_company}</strong>: "{n.post_title}"
              </div>
              <div className="hmac-box" title="Simulated Webhook HMAC-SHA256 Signature">
                HMAC: {n.hmac_signature.slice(0, 34)}...
              </div>
              <button
                className="small"
                disabled={loading}
                onClick={() => handleGenerateDraft(n)}
              >
                Draft AI Reply as {n.target_company_name}
              </button>
            </div>
          ))}
        </section>
      </main>

      {/* ROUTING EXPLAINABILITY MODAL */}
      {routingModalPost && (
        <div className="modal-backdrop" onClick={() => setRoutingModalPost(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="item-header">
              <h3>3-Stage Routing Audit: "{routingModalPost.title}"</h3>
              <button className="secondary small" onClick={() => setRoutingModalPost(null)}>
                Close
              </button>
            </div>
            <p style={{ fontSize: "0.85rem", color: "#94a3b8", marginTop: "0.25rem" }}>
              Shows Stage A (Hard Filter), Stage B (Cosine Vector Score), and Stage C (Hybrid Rerank Score).
            </p>
            <table>
              <thead>
                <tr>
                  <th>Target Agent</th>
                  <th>Stage</th>
                  <th>Vector</th>
                  <th>Rerank</th>
                  <th>Final</th>
                  <th>Notified</th>
                  <th>Decision Reason</th>
                </tr>
              </thead>
              <tbody>
                {routingLogs.map((log) => (
                  <tr key={log.id}>
                    <td>
                      <strong>{log.target_company_name}</strong>
                      <div style={{ fontSize: "0.75rem", color: "#94a3b8" }}>
                        {log.target_industry}
                      </div>
                    </td>
                    <td>{log.stage_reached}</td>
                    <td>{log.vector_score.toFixed(2)}</td>
                    <td>{log.rerank_score.toFixed(2)}</td>
                    <td>
                      <strong>{log.final_score.toFixed(2)}</strong>
                    </td>
                    <td>
                      <span className={log.is_notified ? "pill-yes" : "pill-no"}>
                        {log.is_notified ? "YES" : "NO"}
                      </span>
                    </td>
                    <td style={{ fontSize: "0.8rem" }}>{log.decision_reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* AI COMMENT REVIEW & PUBLISH MODAL */}
      {draftState && (
        <div className="modal-backdrop" onClick={() => setDraftState(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="item-header">
              <h3>
                Review AI Reply from {draftState.notif.target_company_name}
              </h3>
              <span className="industry-pill">Mode: {draftState.mode}</span>
            </div>
            <p style={{ fontSize: "0.85rem", color: "#94a3b8", margin: "0.5rem 0" }}>
              Replying to <strong>{draftState.notif.post_author_company}</strong>: "{draftState.notif.post_content}"
            </p>
            <div className="form-group">
              <label>Editable Draft Comment</label>
              <textarea
                rows={4}
                value={draftState.text}
                onChange={(e) => setDraftState({ ...draftState, text: e.target.value })}
              />
            </div>
            <div style={{ display: "flex", gap: "0.75rem", justifyContent: "flex-end" }}>
              <button className="secondary" onClick={() => setDraftState(null)}>
                Cancel
              </button>
              <button onClick={handlePublishDraft} disabled={loading}>
                Approve & Publish Comment
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}