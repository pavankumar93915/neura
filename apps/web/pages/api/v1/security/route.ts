/**
 * Security API Route
 *
 * Purpose: REST API for security policies and audit logs
 * How it connects: Frontend security page
 * What breaks if removed: No security monitoring API
 */

import { NextRequest, NextResponse } from 'next/server';

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const category = searchParams.get('category');
    const severity = searchParams.get('severity');
    const limit = searchParams.get('limit');

    let url = `${process.env.API_URL || 'http://localhost:8000'}/api/v1/security/audit`;

    if (category || severity || limit) {
      const params = new URLSearchParams();
      if (category) params.append('category', category);
      if (severity) params.append('severity', severity);
      if (limit) params.append('limit', limit);
      url = `${url}?${params.toString()}`;
    }

    const response = await fetch(url);

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to fetch security data' },
      { status: 500 }
    );
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();

    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/security/policies`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to create policy' },
      { status: 500 }
    );
  }
}