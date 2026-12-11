import { QuizData, Source } from "../types";

interface StreamHandlers {
  onRetrieval?: (sources: Source[]) => void;
  onToken?: (text: string) => void;
  onReasoning?: (text: string) => void;
  onWarning?: (message: string) => void;
  onAgentStep?: (step: number, phase: string) => void;
  onToolStart?: (tool: string, args: Record<string, unknown>) => void;
  onToolResult?: (tool: string, ok: boolean, preview: string) => void;
  onQuiz?: (quiz: QuizData) => void;
  onDone?: () => void;
  onError?: (err: Error) => void;
}

const TOOL_LABELS: Record<string, string> = {
  search_party_knowledge: "检索党建知识库",
  get_my_party_profile: "读取党员档案",
  list_my_tasks: "查询党建待办",
  get_workflow_status: "核对发展流程",
  read_uploaded_files: "读取上传材料",
};

export function agentToolLabel(name: string): string {
  return TOOL_LABELS[name] || name;
}

/** 调用真正的多步 Agent Runtime，而不是固定 RAG 流程。 */
export async function streamAgentMessage(
  sessionId: string,
  payload: { message: string; file_ids?: string[]; model?: string; max_steps?: number },
  handlers: StreamHandlers
) {
  return streamSse(`/api/agent/sessions/${sessionId}/runs`, {
    message: payload.message,
    file_ids: payload.file_ids || [],
    model: payload.model || "deepseek-chat",
    max_steps: payload.max_steps || 6,
  }, handlers);
}

async function streamSse(url: string, body: Record<string, unknown>, handlers: StreamHandlers) {
  try {
    const token = localStorage.getItem("access_token");
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error((await response.text()) || `服务器响应异常: ${response.status}`);
    if (!response.body) throw new Error("响应正文为空，无法读取流");
    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let eventName = "";
    let doneReceived = false;
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const raw of lines) {
        const line = raw.trim();
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        if (!line.startsWith("data:")) continue;
        const data = JSON.parse(line.slice(5).trim());
        if (eventName === "agent_step") handlers.onAgentStep?.(data.step, data.phase);
        else if (eventName === "tool_start") handlers.onToolStart?.(data.tool, data.arguments || {});
        else if (eventName === "tool_result") handlers.onToolResult?.(data.tool, data.ok, data.preview || "");
        else if (eventName === "quiz") handlers.onQuiz?.(data.quiz);
        else if (eventName === "token") handlers.onToken?.(data.content || "");
        else if (eventName === "done") { doneReceived = true; handlers.onDone?.(); }
        else if (eventName === "error") handlers.onError?.(new Error(data.message || "未知错误"));
        eventName = "";
      }
    }
    if (!doneReceived) handlers.onDone?.();
  } catch (error: any) {
    handlers.onError?.(error instanceof Error ? error : new Error(String(error)));
  }
}

/**
 * Custom SSE (Server-Sent Events) Stream fetcher using fetch and ReadableStream.
 * Handles custom server event streams with retrieval, reasoning, token, and done events.
 */
export async function streamChatMessage(
  sessionId: string,
  payload: {
    content: string;
    file_ids?: string[];
    use_knowledge?: boolean;
    use_web_search?: boolean;
    model?: string;
  },
  handlers: StreamHandlers
) {
  try {
    const token = localStorage.getItem("access_token");
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`/api/chat/sessions/${sessionId}/messages`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        content: payload.content,
        file_ids: payload.file_ids || [],
        use_knowledge: payload.use_knowledge ?? true,
        use_web_search: payload.use_web_search ?? false,
        model: payload.model || "deepseek-v4-flash",
      }),
    });

    if (!response.ok) {
      const errText = await response.text();
      throw new Error(errText || `服务器响应异常: ${response.status}`);
    }

    if (!response.body) {
      throw new Error("响应正文为空，无法读取流");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      // Decode the binary chunk to string and append to buffer
      buffer += decoder.decode(value, { stream: true });

      // Split buffer into lines to parse SSE formatting
      const lines = buffer.split("\n");
      // Keep the last incomplete line in the buffer
      buffer = lines.pop() || "";

      let currentEvent = "";

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;

        if (trimmed.startsWith("event:")) {
          currentEvent = trimmed.substring(6).trim();
        } else if (trimmed.startsWith("data:")) {
          const dataStr = trimmed.substring(5).trim();
          try {
            const parsed = JSON.parse(dataStr);

            if (currentEvent === "retrieval") {
              if (handlers.onRetrieval && parsed.chunks) {
                handlers.onRetrieval(parsed.chunks);
              }
            } else if (currentEvent === "reasoning") {
              // 思考过程（仅思考类模型有），单独展示让用户知道正在思考
              if (handlers.onReasoning && parsed.content) {
                handlers.onReasoning(parsed.content);
              }
            } else if (currentEvent === "token") {
              if (handlers.onToken && parsed.content) {
                handlers.onToken(parsed.content);
              }
            } else if (currentEvent === "warning") {
              if (handlers.onWarning && parsed.message) {
                handlers.onWarning(parsed.message);
              }
            } else if (currentEvent === "done") {
              if (handlers.onDone) {
                handlers.onDone();
              }
            } else if (currentEvent === "error") {
              if (handlers.onError) {
                handlers.onError(new Error(parsed.message || "未知错误"));
              }
            }
          } catch (e) {
            console.warn("Failed to parse SSE line data as JSON:", dataStr, e);
          }
          // Reset event name after processing data line
          currentEvent = "";
        }
      }
    }

    // Process any remaining bytes in the buffer
    if (buffer.trim()) {
      const trimmed = buffer.trim();
      if (trimmed.startsWith("data:")) {
        const dataStr = trimmed.substring(5).trim();
        try {
          const parsed = JSON.parse(dataStr);
          if (parsed.content) {
            // Could be reasoning or token — treat as token by default
            if (handlers.onToken) {
              handlers.onToken(parsed.content);
            }
          }
        } catch (e) {
          // ignore
        }
      }
    }

    if (handlers.onDone) {
      handlers.onDone();
    }
  } catch (error: any) {
    console.error("SSE stream failed:", error);
    if (handlers.onError) {
      handlers.onError(error);
    } else {
      throw error;
    }
  }
}
