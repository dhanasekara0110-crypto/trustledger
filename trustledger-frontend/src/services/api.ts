import axios, { AxiosError } from "axios";
import type {
  AuditLog,
  AuthUser,
  Donation,
  Expense,
  ExpenseCategory,
  ExpenseSummary,
  Member,
  MemberReportRow,
  Paginated,
  Payment,
  Summary,
} from "../types";

/**
 * Central API service. Base URL comes from VITE_API_BASE_URL.
 * Every endpoint path lives in ENDPOINTS.
 */
const baseURL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

export const ENDPOINTS = {
  token: "/auth/token/",
  webRefresh: "/auth/refresh/",
  logout: "/auth/logout/",
  mfaVerify: "/auth/mfa/verify/",
  mfaSetup: "/auth/mfa/setup/",
  mfaEnable: "/auth/mfa/enable/",
  mfaDisable: "/auth/mfa/disable/",
  changePassword: "/auth/change-password/",
  passwordReset: "/auth/password-reset/",
  passwordResetConfirm: "/auth/password-reset/confirm/",
  me: "/auth/me/",
  members: "/members/",
  payments: "/payments/",
  donations: "/donations/",
  expenses: "/expenses/",
  auditLogs: "/audit-logs/",
  summary: "/reports/summary/",
  memberReport: "/reports/member-wise/",
} as const;

// Access token lives in memory only.
// Refresh token is an HttpOnly cookie.
let accessToken: string | null = null;

export const tokenStore = {
  access: () => accessToken,

  set(access: string) {
    accessToken = access;
  },

  clear() {
    accessToken = null;
  },
};

const WEB_HEADERS = { "X-TL-Client": "web" };

export const api = axios.create({
  baseURL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
    ...WEB_HEADERS,
  },
});

api.interceptors.request.use((config) => {
  const t = tokenStore.access();

  if (t) {
    config.headers.Authorization = `Bearer ${t}`;
  }

  return config;
});

let refreshing: Promise<string | null> | null = null;

/** Ask backend for a new access token using the HttpOnly refresh cookie. */
export async function refreshAccess(): Promise<string | null> {
  try {
    const res = await axios.post(
      `${baseURL}${ENDPOINTS.webRefresh}`,
      {},
      {
        withCredentials: true,
        headers: WEB_HEADERS,
      },
    );

    const access: string = res.data.access;

    tokenStore.set(access);

    return access;
  } catch {
    return null;
  }
}

api.interceptors.response.use(
  (r) => r,

  async (error: AxiosError) => {
    const original = error.config as
      | (typeof error.config & { _retried?: boolean })
      | undefined;

    const isAuthCall =
      original?.url?.startsWith("/auth/token") ||
      original?.url?.startsWith(ENDPOINTS.webRefresh) ||
      original?.url?.startsWith(ENDPOINTS.mfaVerify);

    if (
      error.response?.status === 401 &&
      original &&
      !original._retried &&
      !isAuthCall
    ) {
      original._retried = true;

      refreshing =
        refreshing ?? refreshAccess().finally(() => (refreshing = null));

      const fresh = await refreshing;

      if (fresh) {
        original.headers.Authorization = `Bearer ${fresh}`;
        return api(original);
      }

      tokenStore.clear();
      window.dispatchEvent(new Event("tl:logout"));
    }

    return Promise.reject(error);
  },
);

/** Turn any thrown value into a readable message (DRF-aware). */
export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    if (!err.response) {
      return "Cannot reach the server. Check your connection and the API address.";
    }

    const d = err.response.data as unknown;

    if (typeof d === "string" && d.length < 300 && !d.trim().startsWith("<")) {
      return d;
    }

    if (d && typeof d === "object") {
      const o = d as Record<string, unknown>;

      if (typeof o.detail === "string") {
        return o.detail;
      }

      const first = Object.entries(o)[0];

      if (first) {
        const [k, v] = first;
        const text = Array.isArray(v) ? String(v[0]) : String(v);

        return k === "non_field_errors" ? text : `${k}: ${text}`;
      }
    }

    if (err.response.status === 404) {
      return "This feature is not available on the server yet (404).";
    }

    return `Request failed (${err.response.status}).`;
  }

  return err instanceof Error ? err.message : "Something went wrong.";
}

/** Field-level errors from a DRF 400 response. */
export function fieldErrors(err: unknown): Record<string, string> {
  const out: Record<string, string> = {};

  if (
    axios.isAxiosError(err) &&
    err.response?.status === 400 &&
    typeof err.response.data === "object" &&
    err.response.data
  ) {
    for (const [k, v] of Object.entries(
      err.response.data as Record<string, unknown>,
    )) {
      out[k] = Array.isArray(v) ? String(v[0]) : String(v);
    }
  }

  return out;
}

export type Params = Record<string, string | number | undefined | null>;

function clean(params?: Params) {
  if (!params) return undefined;

  const o: Record<string, string | number> = {};

  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      o[k] = v;
    }
  }

  return o;
}

/** Accepts both paginated and plain-array DRF responses. */
async function list<T>(path: string, params?: Params): Promise<Paginated<T>> {
  const { data } = await api.get<Paginated<T> | T[]>(path, {
    params: clean(params),
  });

  if (Array.isArray(data)) {
    return {
      count: data.length,
      next: null,
      previous: null,
      results: data,
    };
  }

  return data;
}

export const PAGE_SIZE = 10;

export interface LoginResult {
  access?: string;
  user?: AuthUser;
  mfa_required?: boolean;
  mfa_token?: string;
}

export const authApi = {
  async login(username: string, password: string) {
    const { data } = await api.post<LoginResult>("/auth/token/", {
      username,
      password,
    });

    return data;
  },

  async verifyMfa(mfa_token: string, code: string) {
    const { data } = await api.post<LoginResult>(ENDPOINTS.mfaVerify, {
      mfa_token,
      code,
    });

    return data;
  },

  async me() {
    const { data } = await api.get<AuthUser>(ENDPOINTS.me);
    return data;
  },

  async logout() {
    try {
      await api.post(ENDPOINTS.logout, {});
    } catch {
      /* already signed out */
    }
  },

  mfaSetup: async () =>
    (
      await api.post<{
        secret: string;
        otpauth_uri?: string;
        uri?: string;
      }>(ENDPOINTS.mfaSetup)
    ).data,

  mfaEnable: async (code: string) =>
    (await api.post(ENDPOINTS.mfaEnable, { code })).data,

  mfaDisable: async (password: string, code: string) =>
    (await api.post(ENDPOINTS.mfaDisable, { password, code })).data,

  changePassword: async (old_password: string, new_password: string) =>
    (
      await api.post(ENDPOINTS.changePassword, {
        old_password,
        new_password,
      })
    ).data,

  requestReset: async (email: string) =>
    (await api.post(ENDPOINTS.passwordReset, { email })).data,

  confirmReset: async (uid: string, token: string, new_password: string) =>
    (
      await api.post(ENDPOINTS.passwordResetConfirm, {
        uid,
        token,
        new_password,
      })
    ).data,
};

export interface MemberSummary {
  all_time: {
    total_contribution: string;
    txn_count: number;
    target_amount: string | null;
    remaining_balance: string | null;
    overpaid_amount: string | null;
  };

  range: {
    total: string;
    txn_count: number;
    cash_total: string;
    upi_total: string;
  };

  breakdown: {
    method: string;
    total: string;
    count: number;
  }[];
}

export const membersApi = {
  summary: async (id: string | number, p?: Params) =>
    (
      await api.get<MemberSummary>(`${ENDPOINTS.members}${id}/summary/`, {
        params: clean(p),
      })
    ).data,

  list: (p?: Params) =>
    list<Member>(ENDPOINTS.members, {
      page_size: PAGE_SIZE,
      ...p,
    }),

  all: () =>
    list<Member>(ENDPOINTS.members, {
      page_size: 200,
      ordering: "name",
    }),

  get: async (id: string | number) =>
    (await api.get<Member>(`${ENDPOINTS.members}${id}/`)).data,

  create: async (b: Partial<Member>) =>
    (await api.post<Member>(ENDPOINTS.members, b)).data,

  update: async (id: number, b: Partial<Member>) =>
    (await api.patch<Member>(`${ENDPOINTS.members}${id}/`, b)).data,
};

/** Payments are append-only from the UI: list + create, never edit/delete. */
export interface PaymentInput {
  member: number;
  amount: string;
  method: "cash" | "upi";
  date?: string;
  time?: string;
  reference?: string;
  description?: string;
  confirm_duplicate?: boolean;
}

/** Extra data on a 409 duplicate suspected response. */
export function isDuplicateSuspected(err: unknown): boolean {
  return (
    axios.isAxiosError(err) &&
    err.response?.status === 409 &&
    (err.response.data as { code?: string })?.code === "duplicate_suspected"
  );
}

/** Payments are append-only: list, create, reverse. Never edited or deleted. */
export const paymentsApi = {
  list: (p?: Params) =>
    list<Payment>(ENDPOINTS.payments, {
      page_size: PAGE_SIZE,
      ...p,
    }),

  forMember: (member: string | number) =>
    list<Payment>(ENDPOINTS.payments, {
      member,
      page_size: 200,
      ordering: "-date",
    }),

  /** Generate one idempotency key per form-open and reuse for retries. */
  create: async (b: PaymentInput, idempotencyKey: string) =>
    (
      await api.post<Payment>(ENDPOINTS.payments, b, {
        headers: {
          "Idempotency-Key": idempotencyKey,
        },
      })
    ).data,

  reverse: async (id: number, reason: string) =>
    (await api.post<Payment>(`${ENDPOINTS.payments}${id}/reverse/`, { reason }))
      .data,
};

export const donationsApi = {
  list: (p?: Params) =>
    list<Donation>(ENDPOINTS.donations, {
      page_size: PAGE_SIZE,
      ...p,
    }),

  create: async (b: Partial<Donation>) =>
    (await api.post<Donation>(ENDPOINTS.donations, b)).data,
};

/* =========================================
   EXPENSE API
========================================= */

/** Data required to create an expense. */
export interface ExpenseInput {
  title: string;
  amount: string;
  category: number;
  date?: string;
  description?: string;
  payment_method?: "cash" | "upi";
  reference?: string;
}

/** Expenses API: list, summary, categories, create and reverse. */
export const expensesApi = {
  /** List expenses with pagination and filters. */
  list: (p?: Params) =>
    list<Expense>(ENDPOINTS.expenses, {
      page_size: PAGE_SIZE,
      ordering: "-date",
      ...p,
    }),

  /** Get expense summary. */
  summary: async (p?: Params) =>
    (
      await api.get<ExpenseSummary>(`${ENDPOINTS.expenses}summary/`, {
        params: clean(p),
      })
    ).data,

  /** Get available expense categories. */
  categories: async () => {
    const { data } = await api.get<
      ExpenseCategory[] | Paginated<ExpenseCategory>
    >(`${ENDPOINTS.expenses}categories/`);

    return Array.isArray(data) ? data : data.results;
  },

  /**
   * Create expense with idempotency protection.
   * Reuse the same key when retrying the same submission.
   */
  create: async (b: ExpenseInput, idempotencyKey: string) =>
    (
      await api.post<Expense>(ENDPOINTS.expenses, b, {
        headers: {
          "Idempotency-Key": idempotencyKey,
        },
      })
    ).data,

  /** Reverse an expense. */
  reverse: async (id: number, reason: string) =>
    (await api.post<Expense>(`${ENDPOINTS.expenses}${id}/reverse/`, { reason }))
      .data,
};

/* =========================================
   AUDIT API
========================================= */

export const auditApi = {
  list: (p?: Params) =>
    list<AuditLog>(ENDPOINTS.auditLogs, {
      page_size: PAGE_SIZE,
      ...p,
    }),
};

/* =========================================
   REPORTS API
========================================= */

export const reportsApi = {
  summary: async (p?: Params) =>
    (
      await api.get<Summary>(ENDPOINTS.summary, {
        params: clean(p),
      })
    ).data,

  memberWise: async (p?: Params) => {
    const { data } = await api.get<
      MemberReportRow[] | Paginated<MemberReportRow>
    >(ENDPOINTS.memberReport, {
      params: clean(p),
    });

    return Array.isArray(data) ? data : data.results;
  },
};

/** Optional contact endpoint. Returns null when none is configured. */
export const contactEndpoint =
  (import.meta.env.VITE_CONTACT_ENDPOINT ?? "").trim() || null;

export async function sendContact(body: {
  name: string;
  email: string;
  subject: string;
  message: string;
}) {
  if (!contactEndpoint) {
    throw new Error("No contact endpoint is configured.");
  }

  await api.post(contactEndpoint, body);
}
