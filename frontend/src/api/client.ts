export class ApiError extends Error {
  readonly status: number

  constructor(status: number) {
    super(`API request failed (${status})`)
    this.name = 'ApiError'
    this.status = status
  }
}

type ApiPath = '/health'
  | '/ready'
  | `/api/v1/${string}`

export class ApiClient {
  private readonly apiKey: string

  constructor(apiKey = '') {
    this.apiKey = apiKey
  }

  async request(
    path: ApiPath,
    signal?: AbortSignal,
    payload?: unknown,
    accept = 'application/json',
    mutation?: 'PATCH' | 'DELETE',
  ): Promise<Response> {
    if (!path.startsWith('/') || path.startsWith('//') || path.includes('\\')) {
      throw new Error('Invalid API destination')
    }
    const url = new URL(path, window.location.origin)

    const protectedPath =
      url.pathname.startsWith('/api/v1/')

    if (
      url.origin !== window.location.origin ||
      (
        !protectedPath &&
        url.pathname !== '/health' &&
        url.pathname !== '/ready'
      )
    ) {
      throw new Error('Invalid API destination')
    }

    const headers = new Headers({
      Accept: accept,
    })

    if (protectedPath && this.apiKey) {
      headers.set(
        'Authorization',
        `Bearer ${this.apiKey}`,
      )
    }

    if (mutation !== undefined && (payload === undefined || !protectedPath)) {
      throw new Error('Invalid mutation destination')
    }

    if (payload !== undefined) {
      if (!protectedPath) {
        throw new Error('Invalid POST destination')
      }

      headers.set('Content-Type', 'application/json')
    }

    const response = await fetch(url, {
      method: mutation ?? (payload === undefined ? 'GET' : 'POST'),

      body: payload === undefined
        ? undefined
        : JSON.stringify(payload),
      headers,
      signal,
      credentials: 'omit',
      redirect: 'error',
      cache: 'no-store',
      mode: 'same-origin',
    })

    if (!response.ok) {
      await response.body?.cancel().catch(() => {})
      throw new ApiError(response.status)
    }

    if (response.status === 204 && mutation === 'DELETE') return response

    const contentType =
      response.headers.get('content-type') ?? ''

    if (contentType.split(';')[0].trim().toLowerCase() !== accept) {
      await response.body?.cancel().catch(() => {})
      throw new Error('Invalid API response')
    }

    return response
  }

  async health(): Promise<boolean> {
    const response = await this.request(
      '/health',
      AbortSignal.timeout(5000),
    )

    const data = await response.json()

    return data?.status === 'ok'
  }

  async verifyKey(): Promise<boolean> {
    const response = await this.request(
      '/api/v1/knowledge/stats',
      AbortSignal.timeout(5000),
    )

    await response.body?.cancel()

    return true
  }
}
