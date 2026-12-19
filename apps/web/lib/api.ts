/**
 * API Client - HTTP client for frontend-backend communication
 *
 * Purpose: Centralized API calls with error handling and auth
 * How it connects: All frontend components
 * What breaks if removed: No API communication
 */

interface ApiResponse<T> {
  data: T;
  status: number;
  message?: string;
}

class ApiClient {
  private baseUrl: string;
  private defaultHeaders: Record<string, string>;

  constructor() {
    this.baseUrl = process.env.NEXT_PUBLIC_API_URL || '/api/v1';
    this.defaultHeaders = {
      'Content-Type': 'application/json',
    };
  }

  private async request<T>(
    method: string,
    url: string,
    data?: any
  ): Promise<ApiResponse<T>> {
    const response = await fetch(`${this.baseUrl}${url}`, {
      method,
      headers: this.defaultHeaders,
      body: data ? JSON.stringify(data) : undefined,
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ message: 'API request failed' }));
      throw new Error(error.message || `HTTP ${response.status}`);
    }

    return response.json();
  }

  get<T>(url: string): Promise<ApiResponse<T>> {
    return this.request<T>('GET', url);
  }

  post<T>(url: string, data?: any): Promise<ApiResponse<T>> {
    return this.request<T>('POST', url, data);
  }

  put<T>(url: string, data?: any): Promise<ApiResponse<T>> {
    return this.request<T>('PUT', url, data);
  }

  patch<T>(url: string, data?: any): Promise<ApiResponse<T>> {
    return this.request<T>('PATCH', url, data);
  }

  delete<T>(url: string): Promise<ApiResponse<T>> {
    return this.request<T>('DELETE', url);
  }

  // SSE Streaming endpoint
  stream<T>(url: string, data?: any, onMessage?: (chunk: T) => void): Promise<void> {
    return new Promise((resolve, reject) => {
      const response = fetch(`${this.baseUrl}${url}`, {
        method: data ? 'POST' : 'GET',
        headers: this.defaultHeaders,
        body: data ? JSON.stringify(data) : undefined,
      });

      response.then(res => {
        if (!res.ok) {
          reject(new Error(`HTTP ${res.status}`));
          return;
        }

        const reader = res.body?.getReader();
        const decoder = new TextDecoder();

        if (!reader) {
          reject(new Error('No reader available'));
          return;
        }

        const processStream = async () => {
          try {
            while (true) {
              const { done, value } = await reader.read();
              if (done) {
                resolve();
                break;
              }

              const chunk = decoder.decode(value, { stream: true });
              if (onMessage) {
                onMessage(JSON.parse(chunk) as T);
              }
            }
          } catch (err) {
            reject(err);
          }
        };

        processStream();
      }).catch(reject);
    });
  }
}

export const api = new ApiClient();