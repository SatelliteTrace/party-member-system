export interface QuizIntent {
  topic: string;
  count: number;
}

/**
 * 低延迟的自然语言出题意图识别。
 * 复杂或未覆盖的表达仍会交给后端 Agent，由 generate_party_quiz 工具兜底。
 */
export function parseQuizIntent(input: string): QuizIntent | null {
  const text = input.trim().replace(/[？?！!。]+$/g, "");
  if (!text) return null;

  const hasQuizNoun = /(自测|测验|测试|练习题|选择题|题目|出题|考考我|测测我|(?:的|道|个)\s*题|\d+\s*(?:道|个)?\s*题)/.test(text);
  const hasQuizAction = /(请|帮我|给我|为我|生成|出|来|设计|拟|考考我|测测我|练习)/.test(text);
  if (!hasQuizNoun || !hasQuizAction) return null;

  // 排除讨论“如何出题”等元问题。
  if (/(如何|怎么|为什么|能否).{0,6}(出题|设计题目)/.test(text) && !/(帮我|给我|请你|为我)/.test(text)) {
    return null;
  }

  const countMatch = text.match(/(\d{1,2})\s*(?:道|个)?\s*(?:道题|题|选择题|练习题)?/);
  const count = Math.min(Math.max(countMatch ? Number(countMatch[1]) : 5, 1), 20);

  const topicPatterns = [
    /(?:关于|围绕|根据|基于)\s*(.+?)(?:的)?(?:\d+\s*(?:道|个)?\s*)?(?:自测题|选择题|练习题|题目|题|测验|测试|考考我|测测我|$)/,
    /(?:自测题|测验|测试|练习题)\s*(?:关于)?\s*(.+?)(?:\s*\d+\s*(?:题|道题|道))?$/,
    /(?:出|生成|设计|拟|来)\s*(?:\d+\s*(?:道|个)?\s*)?(?:关于)?\s*(.+?)(?:的)?(?:自测题|选择题|练习题|题目|题)$/,
    /(?:考考我|测测我)[，,：:\s]*(?:关于)?\s*(.+)$/,
    /(?:来|出)\s*(?:\d+\s*(?:道|个)?\s*)?(.+?)(?:选择题|练习题|题)$/,
  ];

  let topic = "";
  for (const pattern of topicPatterns) {
    const match = text.match(pattern);
    if (match?.[1]) {
      topic = match[1].trim();
      break;
    }
  }
  topic = topic
    .replace(/^关于/, "")
    .replace(/(?:请|帮我|给我|为我)/g, "")
    .replace(/\d+\s*(?:道|个)?$/g, "")
    .replace(/的$/g, "")
    .trim();

  // 明确有出题意图但没有主题时，交给 Agent 追问。
  return topic ? { topic, count } : null;
}
