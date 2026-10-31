import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  ask,
  feedback,
  getConfig,
  getProducts,
  history,
  type ChatRequest,
  type ChatResponse,
  type Citation,
  type Company,
  type Message,
  type Mode,
  type Product,
} from "../../api/client";
import { scenarios } from "../../mocks/scenarios";
import replays from "../../mocks/replays.json";

interface Session {
  id: string;
  title: string;
  mode: Mode;
  scenario: string;
  date: string;
  company: Company;
  productId?: number | null;
  replayKey?: string;
}
const EMPTY_MESSAGES: Message[] = [];
const today = () => new Date().toLocaleDateString("en-CA");
const sourceRecord = (id: string) => replays.cases.find((r) => r.id === id);
function readSessions(): Session[] {
  try {
    const data: unknown = JSON.parse(
      localStorage.getItem("ai-test-ui:sessions:v1") || "[]",
    );
    if (!Array.isArray(data)) return [];
    return data
      .filter(
        (s) =>
          s &&
          typeof s.id === "string" &&
          s.id.startsWith("ui-test-") &&
          typeof s.title === "string" &&
          ["mock", "live"].includes(s.mode) &&
          typeof s.scenario === "string" &&
          typeof s.date === "string" &&
          s.company &&
          typeof s.company === "object",
      )
      .slice(0, 30);
  } catch {
    return [];
  }
}

export function useWorkspace() {
  const [mode, setMode] = useState<Mode>(() =>
    new URLSearchParams(window.location.search).get("mode") === "replay"
      ? "replay"
      : "mock",
  );
  const [mobileSidebar, setMobileSidebar] = useState(false);
  const [sessions, setSessions] = useState<Session[]>(readSessions);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [cache, setCache] = useState<Record<string, Message[]>>({});
  const [scenario, setScenario] = useState("answered");
  const [company, setCompany] = useState<Company>({});
  const [products, setProducts] = useState<Product[]>([]);
  const [productId, setProductId] = useState<number | null>(null);
  const [productError, setProductError] = useState("");
  const [productsLoading, setProductsLoading] = useState(false);
  const [productRefresh, setProductRefresh] = useState(0);
  const [date, setDate] = useState(today);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [connection, setConnection] = useState<"checking" | "ok" | "error">(
    "checking",
  );
  const [liveEnabled, setLiveEnabled] = useState(false);
  const [publicMode, setPublicMode] = useState(false);
  const [source, setSource] = useState<Citation | null>(null);
  const [modal, setModal] = useState<"profile" | "debug" | null>(null);
  const [lastRequest, setLastRequest] = useState<ChatRequest | null>(null);
  const [lastResponse, setLastResponse] = useState<ChatResponse | null>(null);
  const [feedbackTarget, setFeedbackTarget] = useState<{
    id: string;
    correct: boolean;
  } | null>(null);
  const [feedbackNote, setFeedbackNote] = useState("");
  const [feedbackBusy, setFeedbackBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [waitingSeconds, setWaitingSeconds] = useState(0);
  const bottom = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const active = sessions.find((s) => s.id === activeId);
  const messages = activeId
    ? cache[activeId] || EMPTY_MESSAGES
    : EMPTY_MESSAGES;
  const replay = active?.replayKey ? sourceRecord(active.replayKey) : null;
  const selectedScenario = scenarios.find((s) => s.id === scenario)!;

  async function checkConnection() {
    setConnection("checking");
    try {
      const config = await getConfig();
      setLiveEnabled(config.live_enabled);
      setPublicMode(config.public_mode === true);
      if (config.public_mode) setMode("live");
      setConnection("ok");
    } catch {
      setLiveEnabled(false);
      setConnection("error");
    }
  }
  useEffect(() => {
    void checkConnection();
  }, []);
  useEffect(() => {
    if (mode !== "live" || !liveEnabled) return;
    let cancelled = false;
    setProductsLoading(true);
    setProductError("");
    getProducts()
      .then((result) => {
        if (!cancelled) setProducts(result.items);
      })
      .catch((error: unknown) => {
        if (!cancelled)
          setProductError(
            error instanceof Error ? error.message : "Chưa tải được sản phẩm.",
          );
      })
      .finally(() => {
        if (!cancelled) setProductsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [mode, liveEnabled, productRefresh]);
  useEffect(() => {
    try {
      localStorage.setItem(
        "ai-test-ui:sessions:v1",
        JSON.stringify(
          sessions.filter((s) => s.mode !== "replay").slice(0, 30),
        ),
      );
    } catch {
      /* Private mode may deny local storage. */
    }
  }, [sessions]);
  useEffect(() => {
    if (messages.length || busy)
      bottom.current?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
        block: "end",
      });
  }, [activeId, messages.length, busy]);
  useEffect(() => {
    if (
      !busy &&
      activeId &&
      mode !== "replay" &&
      window.matchMedia("(pointer: fine)").matches
    ) {
      input.current?.focus({ preventScroll: true });
    }
  }, [busy, activeId, mode]);
  useEffect(() => {
    if (!busy) {
      setWaitingSeconds(0);
      return;
    }
    const timer = window.setInterval(
      () => setWaitingSeconds((n) => n + 1),
      1000,
    );
    return () => clearInterval(timer);
  }, [busy]);

  function resetView() {
    setSource(null);
    setError("");
    setNotice("");
    setDraft("");
    setLastRequest(null);
    setLastResponse(null);
  }
  function changeMode(next: Mode) {
    if (publicMode && next !== "live") return;
    if (pending.current || (next === "live" && !liveEnabled)) return;
    setMode(next);
    const url = new URL(window.location.href);
    url.searchParams.set("mode", next);
    window.history.replaceState(null, "", url);
    setActiveId(null);
    setProductId(null);
    resetView();
  }
  function newSession(nextScenario = scenario): Session {
    setMobileSidebar(false);
    const session: Session = {
      id: `ui-test-${crypto.randomUUID()}`,
      title: "Phiên thử mới",
      mode,
      scenario: nextScenario,
      date,
      company: { ...company },
      productId,
    };
    setSessions((previous) => [session, ...previous].slice(0, 30));
    setCache((previous) => ({ ...previous, [session.id]: [] }));
    setActiveId(session.id);
    resetView();
    return session;
  }
  async function openSession(session: Session) {
    if (pending.current) return;
    setMobileSidebar(false);
    setActiveId(session.id);
    setMode(session.mode);
    setScenario(session.scenario);
    setDate(session.date);
    setCompany(session.company);
    setProductId(session.productId || null);
    resetView();
    if (session.mode === "replay") {
      loadReplay(session.replayKey!);
      return;
    }
    if (cache[session.id]) return;
    pending.current = true;
    setBusy(true);
    try {
      const result = await history(session.mode, session.id);
      setCache((previous) => ({ ...previous, [session.id]: result.messages }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải được lịch sử.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  function loadReplay(id: string) {
    if (pending.current) return;
    setMobileSidebar(false);
    const item = sourceRecord(id)!;
    const response = item.response as ChatResponse;
    const session: Session = {
      id: `replay-${id}`,
      title: item.question,
      mode: "replay",
      scenario: "answered",
      date: item.date,
      company: {},
      replayKey: id,
    };
    setSessions((previous) =>
      [session, ...previous.filter((s) => s.id !== session.id)].slice(0, 30),
    );
    setMode("replay");
    setActiveId(session.id);
    setDate(item.date);
    setCompany({});
    resetView();
    setLastResponse(response);
    setCache((previous) => ({
      ...previous,
      [session.id]: [
        {
          message_id: `question-${id}`,
          role: "user",
          content: item.question,
          citations: [],
        },
        {
          message_id: response.message_id,
          role: "assistant",
          content:
            response.status === "needs_clarification" && response.clarification
              ? response.clarification
              : response.answer || response.clarification || "",
          citations: response.citations,
          clarification: response.clarification,
          response,
        },
      ],
    }));
  }
  async function send(
    question = draft,
    chosenScenario = scenario,
    selectedIds?: number[],
  ) {
    if (pending.current || mode === "replay" || !question.trim()) return;
    if (mode === "live" && !liveEnabled) {
      setError("Model thật đang khóa ở server.");
      return;
    }
    if (question.length > 8000) {
      setError("Câu hỏi tối đa 8.000 ký tự.");
      return;
    }
    const session =
      active && active.mode === mode && active.scenario === chosenScenario
        ? active
        : newSession(chosenScenario);
    pending.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    setDraft("");
    setScenario(chosenScenario);
    setSessions((previous) =>
      previous.map((s) =>
        s.id === session.id
          ? {
              ...s,
              title: active?.id === session.id ? s.title : question.trim(),
              company: { ...company },
              productId,
              date,
            }
          : s,
      ),
    );
    setCache((previous) => ({
      ...previous,
      [session.id]: [
        ...(previous[session.id] || []),
        {
          message_id: crypto.randomUUID(),
          role: "user",
          content: question.trim(),
          citations: [],
        },
      ],
    }));
    const request: ChatRequest = {
      session_id: session.id,
      question: question.trim(),
      company_context: company,
      ...(date ? { as_of_date: date } : {}),
      ...(mode === "live" && (selectedIds?.length || productId)
        ? { product_ids: selectedIds || [productId!] }
        : {}),
    };
    setLastRequest(request);
    setLastResponse(null);
    const started = performance.now();
    try {
      const response = await ask(mode, request, chosenScenario);
      setLastResponse(response);
      setCache((previous) => ({
        ...previous,
        [session.id]: [
          ...(previous[session.id] || []),
          {
            message_id: response.message_id,
            role: "assistant",
            content:
              response.status === "needs_clarification" &&
              response.clarification
                ? response.clarification
                : response.answer || response.clarification || "",
            citations: response.citations,
            clarification: response.clarification,
            response,
            elapsed: (performance.now() - started) / 1000,
          },
        ],
      }));
    } catch (e) {
      setError(
        e instanceof ApiError
          ? `${e.status ? `HTTP ${e.status} · ` : ""}${e.message}`
          : "Không gửi được câu hỏi.",
      );
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  async function reloadHistory() {
    if (!active || active.mode === "replay" || pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      const result = await history(active.mode, active.id);
      setCache((previous) => ({ ...previous, [active.id]: result.messages }));
      setNotice("Đã tải lại lịch sử từ gateway.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải được lịch sử.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  async function saveFeedback(target = feedbackTarget) {
    if (!active || active.mode === "replay" || !target || feedbackBusy) return;
    setFeedbackBusy(true);
    try {
      const result = await feedback(
        active.mode,
        active.id,
        target.id,
        target.correct,
        target.correct ? "" : feedbackNote,
      );
      setCache((previous) => ({
        ...previous,
        [active.id]: (previous[active.id] || []).map((m) =>
          m.message_id === target.id
            ? {
                ...m,
                is_correct: target.correct,
                needs_expert:
                  result.status === "pending_expert" || m.needs_expert,
              }
            : m,
        ),
      }));
      setFeedbackTarget(null);
      setFeedbackNote("");
      setNotice("Đã lưu phản hồi cho câu trả lời.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không lưu được phản hồi.");
      setFeedbackTarget(null);
    } finally {
      setFeedbackBusy(false);
    }
  }

  function startFresh() {
    if (pending.current) return;
    if (mode === "replay") {
      changeMode("mock");
      setDate(today());
    }
    setActiveId(null);
    setProductId(null);
    setMobileSidebar(false);
    resetView();
  }

  return {
    mode,
    setMode,
    mobileSidebar,
    setMobileSidebar,
    sessions,
    activeId,
    cache,
    scenario,
    setScenario,
    company,
    setCompany,
    products,
    productId,
    setProductId,
    productsLoading,
    productError,
    reloadProducts: () => setProductRefresh((n) => n + 1),
    date,
    setDate,
    draft,
    setDraft,
    busy,
    error,
    setError,
    notice,
    connection,
    liveEnabled,
    publicMode,
    source,
    setSource,
    modal,
    setModal,
    lastRequest,
    lastResponse,
    feedbackTarget,
    setFeedbackTarget,
    feedbackNote,
    setFeedbackNote,
    feedbackBusy,
    query,
    setQuery,
    waitingSeconds,
    bottom,
    input,
    active,
    messages,
    replay,
    selectedScenario,
    checkConnection,
    changeMode,
    newSession,
    openSession,
    loadReplay,
    send,
    chooseProduct: (id: number) => {
      const previous = [...messages]
        .reverse()
        .find((message) => message.role === "user");
      if (previous) void send(previous.content, scenario, [id]);
    },
    reloadHistory,
    saveFeedback,
    resetView,
    startFresh,
  };
}
export type Workspace = ReturnType<typeof useWorkspace>;
