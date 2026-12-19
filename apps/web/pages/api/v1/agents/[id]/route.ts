/**
 * Single Agent API Route
 *
 * Purpose: Operations on a single agent
 * How it connects: Frontend agents page
 * What breaks if removed: No individual agent management
 */

import { NextRequest, NextResponse } from 'next/server';

export async function GET(req: NextRequest) {
  try {
    const { pathname } = new URL(req.url);
    const match = pathname.match(/\/api\/v1\/agents\/(\d+)/);
    const agentId = match?.[1];

    if (!agentId) {
      return NextResponse.json(
        { error: 'Agent ID is required' },
        { status: 400 }
      );
    }

    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/agents/${agentId}`);

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: 'Unknown error' }));
      return NextResponse.json(error, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to fetch agent' },
      { status: 500 }
    );
  }
}

export async function PATCH(req: NextRequest) {
  try {
    const { pathname } = new URL(req.url);
    const match = pathname.match(/\/api\/v1\/agents\/(\d+)/);
    const agentId = match?.[1];

    if (!agentId) {
      return NextResponse.json(
        { error: 'Agent ID is required' },
        { status: 400 }
      );
    }

    const body = await req.json();

    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/agents/${agentId}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: 'Unknown error' }));
      return NextResponse.json(error, { status: response.status });
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to update agent' },
      { status: 500 }
    );
  }
}

export async function DELETE(req: NextRequest) {
  try {
    const { pathname } = new URL(req.url);
    const match = pathname.match(/\/api\/v1\/agents\/(\d+)/);
    const agentId = match?.[1];

    if (!agentId) {
      return NextResponse.json(
        { error: 'Agent ID is required' },
        { status: 400 }
      );
    }

    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/agents/${agentId}`, {
      method: 'DELETE',
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: 'Unknown error' }));
      return NextResponse.json(error, { status: response.status });
    }

    return NextResponse.json({ success: true });
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to delete agent' },
      { status: 500 }
    );
  }
}