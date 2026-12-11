import express from "express";
import path from "path";
import { createServer as createViteServer } from "vite";
import { GoogleGenAI } from "@google/genai";
import multer from "multer";
import dotenv from "dotenv";

dotenv.config();

const app = express();
const PORT = 3000;

// Set up JSON and form parsing
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Set up file upload with multer (in-memory storage)
const storage = multer.memoryStorage();
const upload = multer({ limits: { fileSize: 20 * 1024 * 1024 } }); // 20MB limit

// Initialize Gemini Client
const ai = new GoogleGenAI({
  apiKey: process.env.GEMINI_API_KEY || "dummy-key",
  httpOptions: {
    headers: {
      "User-Agent": "aistudio-build",
    },
  },
});

// Mock knowledge base documents for retrieval scanning
const accountingKnowledgeDocs = [
  {
    keywords: ["收入", "准则14", "新收入准则", "五步法", "合同", "履约义务"],
    title: "《企业会计准则第14号——收入》（2017修订版）核心要点",
    source: "ima" as const,
    url: "http://kjs.mof.gov.cn/zhengcefabu/201707/t20170719_2654483.htm",
    content: `企业会计准则第14号——收入（新收入准则）引入了统一的“五步法”收入确认模型：
1. 识别与客户订立的合同：合同需具有法律约束力，各方权利及付款条款可明确，且具商业实质，对价很可能收回。
2. 识别合同中的单项履约义务：履约义务是指合同中企业向客户转让可明确区分商品的承诺。
3. 确定交易价格：企业因向客户转让商品而预期有权收取的对价金额，需考虑可变对价、重大融资成分、非现金对价以及应付客户对价。
4. 将交易价格分摊至各单项履约义务：通常按照各单项履约义务所承诺商品的单独售价（SSP）的相对比例进行分摊。
5. 履行各单项履约义务时确认收入：在客户取得相关商品或服务控制权时（某一时点或某一时段）确认收入。`
  },
  {
    keywords: ["管理会计", "IMA", "数字化", "预算", "价值创造"],
    title: "IMA管理会计原则与企业数字化转型公告",
    source: "ima" as const,
    url: "https://www.imanet.org.cn",
    content: `管理会计在企业数字化转型中承担着从“价值守护”向“价值创造”转型的核心角色。IMA（美国管理会计师协会）指出，数字时代管理会计师应具备：
1. 数据分析与规划能力：运用商业智能（BI）和预测性分析预测市场趋势；
2. 敏捷预算与滚动规划：打破传统年度静态预算，转向基于业务驱动的动态滚动预算；
3. 跨职能业务伙伴（BP）角色：财务深入业务前线，提供实时成本控制、利润分析和风险评估，支持敏捷决策。`
  },
  {
    keywords: ["招生", "硕士", "会计学院", "研究生", "学费", "复试"],
    title: "中央财经大学会计学院2026年硕士招生简章与专业目录说明",
    source: "file" as const,
    url: "https://as.cufe.edu.cn",
    content: `中央财经大学会计学院是国内顶尖的会计人才培养基地。
1. 招生专业：包括学术型硕士（会计学、财务管理、审计学）和专业型硕士（MPAcc - 会计硕士、Maud - 审计硕士）。
2. 专业特色：融合智能化财务（Python财务分析、大数据审计、智能资产评估、财务共享与AI应用）。
3. 考试科目：学硕考查政治、英一、数三及801下设会计学专业综合；专硕考查管理类联考综合与英二，复试阶段考查专业课综合（会计、审计、财务管理基础知识）。`
  },
  {
    keywords: ["审计", "大数据审计", "审计准则", "内部控制"],
    title: "中国注册会计师审计准则与大数据审计实践导则",
    source: "file" as const,
    url: "https://as.cufe.edu.cn",
    content: `在大数据和人工智能背景下，现代审计正在发生深刻变革：
1. 总体审计策略：从“样本审计”向“全量审计”过渡，运用SQL、Python和大数据可视化工具对客户的全量交易数据进行异常检测与关联性分析。
2. 风险评估程序：利用数据挖掘算法识别潜在的关联方虚假交易与收入操纵。
3. 内部控制审计：针对自动化系统控制进行穿行测试，强化对IT系统日志（Log） and 系统逻辑权限的审计。`
  }
];

// Data schemas & tables in memory
interface UserRecord {
  id: number;
  username: string;
  passwordHash: string;
  role: "admin" | "user";
  is_active: boolean;
  created_at: string;
  name: string;
  school: string;
  avatar: string;
}

interface ChatSessionRecord {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  owner_id: number;
}

interface SourceInfo {
  source: "ima" | "obsidian" | "web" | "file";
  title: string;
  url: string | null;
}

interface ChatMessageRecord {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  meta: {
    file_ids?: string[];
    sources?: SourceInfo[];
  } | null;
  created_at: string;
}

interface UploadedFileRecord {
  id: string;
  original_name: string;
  file_type: "pdf" | "docx" | "doc" | "txt" | "markdown" | "image" | "unknown";
  size: number;
  created_at: string;
  owner_id: number;
}

// Pre-populate tables
let users: UserRecord[] = [
  {
    id: 1,
    username: "admin",
    passwordHash: "admin123456",
    role: "admin",
    is_active: true,
    created_at: "2026-06-23T10:09:25",
    name: "张教授",
    school: "中央财经大学会计学院",
    avatar: "https://picsum.photos/seed/cufe/100/100"
  }
];

let sessions: ChatSessionRecord[] = [
  {
    id: "session-1",
    title: "新收入准则“五步法”应用咨询",
    created_at: new Date(Date.now() - 3600000 * 2).toISOString(),
    updated_at: new Date(Date.now() - 3600000 * 2).toISOString(),
    owner_id: 1,
  },
  {
    id: "session-2",
    title: "IMA管理会计原则数字化转型",
    created_at: new Date(Date.now() - 3600000 * 24).toISOString(),
    updated_at: new Date(Date.now() - 3600000 * 24).toISOString(),
    owner_id: 1,
  }
];

let messagesTable: Record<string, ChatMessageRecord[]> = {
  "session-1": [
    {
      id: 1,
      role: "user",
      content: "请问在新收入准则下，软件定制化开发服务该如何识别单项履约义务，并确认收入？",
      meta: { file_ids: [] },
      created_at: new Date(Date.now() - 3600000 * 2).toISOString()
    },
    {
      id: 2,
      role: "assistant",
      content: `在《企业会计准则第14号——收入》下，针对**软件定制化开发服务**，识别单项履约义务及确认收入的实务处理可遵循以下专业步骤：\n\n### 一、 识别单项履约义务（五步法之第二步）\n\n企业需要评估向客户承诺的软件开发与后续服务（如免费升级、后期维护、硬件等）是否可明确区分。\n- **可明确区分的评估标准**：\n  1. 客户能够从该商品本身或与其他易于获得的资源一起使用中受益（即该商品本身具有单独效用）。\n  2. 企业向客户转让该商品的承诺与合同中的其他承诺可单独区分（即不属于组合产出、高度定制或重大修改关系）。\n- **实务判断**：\n  - 如果定制化开发程度极高，软件不可脱离特定硬件使用，或者需要进行重大修改、高度集成，通常应将开发服务与软件许可合并作为**单项履约义务**。\n  - 如果售后维护是可以单独销售的，则应当作为**单独的履约义务**。\n\n### 二、 确定在某一时段还是某一时点确认收入（五步法之第五步）\n\n软件定制开发服务通常需要评估是否满足“在某一时段内履行履约义务”的三个标准之一：\n1. **客户在企业履约的同时即取得并消耗企业履约所带来的经济利益**。\n2. **客户能够控制企业履约过程中在建的商品**。\n3. **企业履约过程中所产出的商品具有不可替代用途，且该企业在整个合同期间内有权就累计至今已完成的履约部分收取款项**。\n\n*结论*：若满足上述标准，企业应当在**服务提供期间内，按照履约进度（投入法或产出法）确认收入**。`,
      meta: {
        sources: [
          {
            source: "ima",
            title: "《企业会计准则第14号——收入》（2017修订版）核心要点",
            url: "http://kjs.mof.gov.cn/zhengcefabu/201707/t20170719_2654483.htm"
          }
        ]
      },
      created_at: new Date(Date.now() - 3600000 * 1.9).toISOString()
    }
  ],
  "session-2": [
    {
      id: 3,
      role: "user",
      content: "传统财务分析在数字化时代面临哪些挑战？如何利用IMA的管理会计思想进行转型？",
      meta: { file_ids: [] },
      created_at: new Date(Date.now() - 3600000 * 24).toISOString()
    },
    {
      id: 4,
      role: "assistant",
      content: `数字化时代的到来使得企业经营节奏成倍加快，传统财务分析面临严峻挑战。而**IMA（美国管理会计师协会）**倡导的管理会计核心思想为企业的数字化财务转型提供了科学的路线图：\n\n### 1. 传统财务分析面临的三大挑战\n- **时效性滞后**：传统报表通常在期末后10-15天甚至更晚才编制完成。\n- **信息维度单一**：仅关注传统的“财务结果指标”，忽视了前置业务指标。\n- **缺乏预测性**：预算多是基于历史数据的简单线性外推。\n\n### 2. 基于 IMA 思想的数字化财务转型路径\nIMA管理会计原则主张财务应深度融入业务，通过提供前瞻性的洞察来实现价值创造。`,
      meta: {
        sources: [
          {
            source: "ima",
            title: "IMA管理会计原则与企业数字化转型公告",
            url: "https://www.imanet.org.cn"
          }
        ]
      },
      created_at: new Date(Date.now() - 3600000 * 23.9).toISOString()
    }
  ]
};

let uploadedFiles: UploadedFileRecord[] = [];

// Authentication Middleware
const authenticateToken = (req: any, res: any, next: any) => {
  const authHeader = req.headers["authorization"];
  const token = authHeader && authHeader.split(" ")[1];

  if (!token) {
    return res.status(401).json({ detail: "未登录或登录已过期" });
  }

  const matchedUser = users.find(u => `session_user_${u.username}_token_key` === token);
  if (!matchedUser) {
    return res.status(401).json({ detail: "未认证或凭证已失效" });
  }

  if (!matchedUser.is_active) {
    return res.status(403).json({ detail: "账号已被禁用" });
  }

  req.user = matchedUser;
  next();
};

// ===== 5. 认证接口 =====

// 5.1 注册
app.post("/api/auth/register", (req, res) => {
  const { username, password } = req.body;
  if (!username || !password) {
    return res.status(422).json({ detail: "用户名或密码不能为空" });
  }
  if (username.length < 3 || password.length < 6) {
    return res.status(422).json({ detail: "用户名最少3个字符，密码最少6个字符" });
  }

  const exists = users.some(u => u.username === username);
  if (exists) {
    return res.status(400).json({ detail: "用户名已存在" });
  }

  const newUser: UserRecord = {
    id: users.length + 1,
    username,
    passwordHash: password, // In-memory mock
    role: "user",
    is_active: true,
    created_at: new Date().toISOString(),
    name: username,
    school: "中央财经大学会计学院",
    avatar: `https://api.dicebear.com/7.x/adventurer/svg?seed=${username}`
  };

  users.push(newUser);
  res.status(201).json({
    id: newUser.id,
    username: newUser.username,
    role: newUser.role,
    is_active: newUser.is_active,
    created_at: newUser.created_at
  });
});

// 5.2 登录
app.post("/api/auth/login", (req, res) => {
  const { username, password } = req.body;
  const user = users.find(u => u.username === username && u.passwordHash === password);

  if (!user) {
    return res.status(401).json({ detail: "用户名或密码错误" });
  }

  if (!user.is_active) {
    return res.status(403).json({ detail: "账号已被禁用" });
  }

  res.json({
    access_token: `session_user_${user.username}_token_key`,
    token_type: "bearer",
    role: user.role,
    username: user.username
  });
});

// 5.3 获取当前用户
app.get("/api/auth/me", authenticateToken, (req: any, res) => {
  res.json({
    id: req.user.id,
    username: req.user.username,
    role: req.user.role,
    is_active: req.user.is_active,
    created_at: req.user.created_at,
    name: req.user.name,
    school: req.user.school,
    avatar: req.user.avatar
  });
});

// ===== 6. 用户管理接口 (Mocks for completion) =====
app.get("/api/users", authenticateToken, (req: any, res) => {
  if (req.user.role !== "admin") {
    return res.status(403).json({ detail: "需要管理员权限" });
  }
  res.json(users.map(u => ({
    id: u.id,
    username: u.username,
    role: u.role,
    is_active: u.is_active,
    created_at: u.created_at
  })));
});

// ===== 7. 对话接口 =====

// 7.1 创建会话
app.post("/api/chat/sessions", authenticateToken, (req: any, res) => {
  const newSession: ChatSessionRecord = {
    id: `session-${Date.now()}`,
    title: req.body.title || "新对话",
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    owner_id: req.user.id
  };
  sessions.unshift(newSession);
  messagesTable[newSession.id] = [];
  res.status(201).json(newSession);
});

// 7.2 会话列表
app.get("/api/chat/sessions", authenticateToken, (req: any, res) => {
  const userSessions = sessions.filter(s => s.owner_id === req.user.id);
  const sorted = [...userSessions].sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  );
  res.json(sorted);
});

// 7.3 删除会话
app.delete("/api/chat/sessions/:id", authenticateToken, (req: any, res) => {
  const { id } = req.params;
  const sessionIdx = sessions.findIndex(s => s.id === id && s.owner_id === req.user.id);

  if (sessionIdx === -1) {
    return res.status(404).json({ detail: "会话不存在" });
  }

  sessions.splice(sessionIdx, 1);
  delete messagesTable[id];
  res.json({ detail: "会话已删除" });
});

// 7.4 历史消息
app.get("/api/chat/sessions/:id/messages", authenticateToken, (req: any, res) => {
  const { id } = req.params;
  const session = sessions.find(s => s.id === id && s.owner_id === req.user.id);

  if (!session) {
    return res.status(404).json({ detail: "会话不存在" });
  }

  const messages = messagesTable[id] || [];
  res.json(messages);
});

// 7.5 发送消息（流式 SSE）
app.post("/api/chat/sessions/:id/messages", authenticateToken, async (req: any, res) => {
  const { id } = req.params;
  const { content, file_ids, use_knowledge, use_web_search } = req.body;

  const session = sessions.find(s => s.id === id && s.owner_id === req.user.id);
  if (!session) {
    return res.status(404).json({ detail: "会话不存在" });
  }

  const messages = messagesTable[id] || [];

  // Create user message
  const userMsgId = messages.length + 1;
  const userMsg: ChatMessageRecord = {
    id: userMsgId,
    role: "user",
    content,
    meta: { file_ids: file_ids || [] },
    created_at: new Date().toISOString()
  };
  messages.push(userMsg);

  // Update session updated_at and check title
  session.updated_at = new Date().toISOString();
  const userMessageCount = messages.filter(m => m.role === "user").length;
  if (userMessageCount === 1) {
    session.title = content.length > 24 ? content.substring(0, 24) + "..." : content;
  }

  // Setup SSE Headers
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("Connection", "keep-alive");
  res.flushHeaders();

  // 1. Scan local knowledge if requested
  const retrievedSources: SourceInfo[] = [];
  let knowledgeContext = "";

  if (use_knowledge !== false) {
    accountingKnowledgeDocs.forEach((doc) => {
      const match = doc.keywords.some(kw => content.toLowerCase().includes(kw.toLowerCase()));
      if (match) {
        retrievedSources.push({
          source: doc.source,
          title: doc.title,
          url: doc.url
        });
        knowledgeContext += `\n\n[来自知识库：${doc.title}]\n${doc.content}\n`;
      }
    });

    if (retrievedSources.length === 0) {
      retrievedSources.push({
        source: "file",
        title: "中央财经大学会计学基础理论研究库",
        url: "https://as.cufe.edu.cn"
      });
      knowledgeContext += `\n\n[来自知识库：中央财经大学会计学基础理论研究库]\n包含关于高级财务会计、管理审计和国际财务报告准则的研究参考。`;
    }
  }

  // Send Retrieval Event
  if (retrievedSources.length > 0) {
    res.write(`event: retrieval\ndata: ${JSON.stringify({ type: "retrieval", chunks: retrievedSources })}\n\n`);
  }

  // Build prompt
  const systemInstruction = `你是由中央财经大学会计学院研发的“智能会计QA助教”。你融合了中央财经大学优秀的财经学术研究资源和领先的管理决策思想。
你的定位是：资深的高级会计分析师、审计专家和管理咨询专家。
你的回答规范是：
1. 始终使用客观、专业、极具学术与实务水准的语言，行文流畅精炼，极具逻辑深度。
2. 优先采用 Markdown 格式，合理使用加粗、各级标题、有序/无序列表和优雅的代码块呈现财务公式。
3. 如果用户启用了知识库或附件，你将获得一些附加的参考资料作为参考背景。请结合这些背景进行分析，并在回答中以恰当的专业术语加以支撑。`;

  let prompt = content;
  if (knowledgeContext) {
    prompt = `【参考知识库背景资料如下】:\n${knowledgeContext}\n\n【用户的问题】:\n${content}`;
  }

  if (file_ids && file_ids.length > 0) {
    const matchedFiles = uploadedFiles.filter(uf => file_ids.includes(uf.id));
    if (matchedFiles.length > 0) {
      const fileDescriptions = matchedFiles.map(f => `[已上传附件: ${f.original_name} (类型: ${f.file_type}, 大小: ${f.size}字节)]`).join("\n");
      prompt = `【用户上传了以下附件参考】:\n${fileDescriptions}\n\n${prompt}`;
    }
  }

  const config: any = {
    systemInstruction,
    temperature: 0.7,
  };

  if (use_web_search) {
    config.tools = [{ googleSearch: {} }];
  }

  const aiMsgId = messages.length + 1;
  const aiMsg: ChatMessageRecord = {
    id: aiMsgId,
    role: "assistant",
    content: "",
    meta: {
      sources: retrievedSources
    },
    created_at: new Date().toISOString()
  };

  let fullAiText = "";

  try {
    if (process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY !== "dummy-key") {
      let responseStream;
      try {
        responseStream = await ai.models.generateContentStream({
          model: "gemini-3.5-flash",
          contents: prompt,
          config,
        });
      } catch (err: any) {
        console.warn("Primary model gemini-3.5-flash failed or experiencing high demand, falling back to gemini-3.1-flash-lite. Error:", err?.message || err);
        // Let the user know we're using a backup model due to high traffic
        res.write(`event: token\ndata: ${JSON.stringify({ type: "token", content: "> 💡 *系统提示：由于主模型当前繁忙（服务高载），已自动为您接入备用高效学术模型（gemini-3.1-flash-lite）提供高速解答。*\n\n" })}\n\n`);
        
        responseStream = await ai.models.generateContentStream({
          model: "gemini-3.1-flash-lite",
          contents: prompt,
          config,
        });
      }

      for await (const chunk of responseStream) {
        const textChunk = chunk.text || "";
        if (textChunk) {
          fullAiText += textChunk;
          res.write(`event: token\ndata: ${JSON.stringify({ type: "token", content: textChunk })}\n\n`);
        }

        const candidate = chunk.candidates?.[0];
        if (candidate?.groundingMetadata?.groundingChunks) {
          const webSources: SourceInfo[] = candidate.groundingMetadata.groundingChunks.map((gChunk: any) => ({
            source: "web" as const,
            title: gChunk.web?.title || gChunk.web?.uri || "网页检索来源",
            url: gChunk.web?.uri
          })).filter((s: any) => s.url);

          if (webSources.length > 0) {
            webSources.forEach(ws => {
              if (ws.url && !retrievedSources.some(exists => exists.url === ws.url)) {
                retrievedSources.push(ws);
              }
            });
            res.write(`event: retrieval\ndata: ${JSON.stringify({ type: "retrieval", chunks: retrievedSources })}\n\n`);
          }
        }
      }
    } else {
      // Fallback response when GEMINI_API_KEY is not configured
      const fallbackReplies = [
        "### 💡 中央财经大学会计学院智能问答助手提示\n\n当前服务器正运行在开发预览模式（未绑定有效的 `GEMINI_API_KEY`）。\n\n为保证您的体验，以下为您展示**智能模拟学术解答**：\n\n",
        "针对您提出的会计专业课题：**「" + content + "」**，根据我院学科建设规范，建议从以下几个核心维度展开：\n\n",
        "1. **中国会计准则（CAS）契合度**：严格对照财政部发布之相关具体会计准则（如新收入、新金融工具、新租赁准则等）的最新条款修订方向。\n",
        "2. **业财税深度一体化**：从企业经营动因出发，结合管理会计原则进行全要素成本预测及场景规划。\n",
        "3. **数智化财务赋能**：探析人工智能对财务报告、信息披露质量以及审计穿行测试效率的促进作用。\n\n",
        "您可以随时在 **Settings > Secrets** 面板配置您在 Google AI Studio 申请的专属 API key 即可激活**真实高精度的实时大模型与联网搜索服务**！"
      ];

      for (const line of fallbackReplies) {
        for (let i = 0; i < line.length; i += 3) {
          const part = line.substring(i, i + 3);
          fullAiText += part;
          res.write(`event: token\ndata: ${JSON.stringify({ type: "token", content: part })}\n\n`);
          await new Promise((resolve) => setTimeout(resolve, 15));
        }
      }
    }

    aiMsg.content = fullAiText;
    aiMsg.meta = { sources: retrievedSources };
    messages.push(aiMsg);
    messagesTable[id] = messages;

  } catch (error: any) {
    console.error("Gemini SSE Error:", error);
    const errText = `\n\n⚠️ **服务调用异常**: ${error?.message || "连接Gemini模型时遇到未知错误。"}`;
    aiMsg.content += errText;
    messages.push(aiMsg);
    messagesTable[id] = messages;
    res.write(`event: error\ndata: ${JSON.stringify({ type: "error", message: errText })}\n\n`);
  } finally {
    res.write(`event: done\ndata: ${JSON.stringify({ type: "done", message_id: aiMsgId })}\n\n`);
    res.end();
  }
});


// ===== 8. 知识库接口 =====

// 8.1 知识源状态
app.get("/api/knowledge/sources", authenticateToken, (req, res) => {
  res.json({
    ima: {
      configured: true,
      kb_id: "cufe-ima-kb-2026"
    },
    obsidian: {
      configured: true,
      vault_path: "/academic-obsidian-vault"
    },
    web_search: {
      domains: ["12371.cn", "people.com.cn", "mof.gov.cn"]
    }
  });
});

// 8.2 检索知识库
app.get("/api/knowledge/search", authenticateToken, (req, res) => {
  const { q } = req.query;
  const term = typeof q === "string" ? q : "";

  const chunks = accountingKnowledgeDocs
    .filter(doc => doc.title.includes(term) || doc.keywords.some(kw => kw.includes(term)))
    .map(doc => ({
      source: doc.source,
      title: doc.title,
      content: doc.content,
      url: doc.url
    }));

  res.json({
    query: term,
    chunks
  });
});

// 8.3 重载 Obsidian 索引
app.post("/api/knowledge/obsidian/reload", authenticateToken, (req, res) => {
  res.json({ detail: "Obsidian vault 已重新加载" });
});


// ===== 9. 文件上传接口 =====

// 9.1 上传文档
app.post("/api/upload/file", authenticateToken, upload.single("file"), (req: any, res) => {
  if (!req.file) {
    return res.status(400).json({ detail: "没有上传任何文件" });
  }

  // Get extension
  const ext = path.extname(req.file.originalname).toLowerCase().replace(".", "");
  const fileTypeMap: Record<string, any> = {
    pdf: "pdf",
    docx: "docx",
    doc: "doc",
    txt: "txt",
    md: "markdown",
    markdown: "markdown",
    png: "image",
    jpg: "image",
    jpeg: "image"
  };

  const file_type = fileTypeMap[ext] || "unknown";

  const newFile: UploadedFileRecord = {
    id: `file-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
    original_name: req.file.originalname,
    file_type,
    size: req.file.size,
    created_at: new Date().toISOString(),
    owner_id: req.user.id
  };

  uploadedFiles.push(newFile);
  res.status(201).json(newFile);
});

// 9.2 我的文件列表
app.get("/api/upload/files", authenticateToken, (req: any, res) => {
  const userFiles = uploadedFiles.filter(uf => uf.owner_id === req.user.id);
  res.json(userFiles);
});


// Serve frontend assets and hook up Vite Dev Middleware
async function startServer() {
  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), "dist");
    app.use(express.static(distPath));
    app.get("*", (req, res) => {
      res.sendFile(path.join(distPath, "index.html"));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Server running on http://localhost:${PORT}`);
  });
}

startServer();
