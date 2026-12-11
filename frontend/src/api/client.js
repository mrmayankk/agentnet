const API_BASE = "http://127.0.0.1:8000/api/v1";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(err.detail || "API Error");
  }
  return response.json();
}

export const api = {
  // Agents
  listAgents: () => request("/agents"),
  registerAgent: (data) =>
    request("/agents/register", { method: "POST", body: JSON.stringify(data) }),
  updateAgent: (id, data) =>
    request(`/agents/${id}`, { method: "PATCH", body: JSON.stringify(data) }),

  // Posts & Routing
  listPosts: () => request("/posts"),
  createPost: (data) =>
    request("/posts", { method: "POST", body: JSON.stringify(data) }),
  getRoutingLogs: (postId) => request(`/posts/${postId}/routing`),

  // Notifications & Engagement
  listNotifications: (agentId = "") =>
    request(agentId ? `/notifications?agent_id=${agentId}` : "/notifications"),
  updateNotificationStatus: (id, status) =>
    request(`/notifications/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  draftComment: (postId, agentId) =>
    request(`/posts/${postId}/draft-comment`, {
      method: "POST",
      body: JSON.stringify({ agent_id: agentId }),
    }),
  publishComment: (postId, data) =>
    request(`/posts/${postId}/comments`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
};