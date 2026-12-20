/**
 * Knowledge API Route
 *
 * Purpose: REST API for RAG knowledge management
 * How it connects: Frontend knowledge page
 * What breaks if removed: No RAG management API
 */

import { NextRequest, NextResponse } from 'next/server';

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const collectionId = searchParams.get('collection');
    const action = searchParams.get('action');

    let url = `${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/collections`;

    // Handle specific actions
    if (action === 'documents') {
      url = `${url}${collectionId ? `/${collectionId}` : ''}/documents`;
    }

    const response = await fetch(url);

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to fetch collections' },
      { status: 500 }
    );
  }
}

export async function POST(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const action = searchParams.get('action');

    if (action === 'search') {
      // Vector search endpoint
      const body = await req.json();
      const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/search`, {
        method: 'POST',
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
    }

    // Create collection
    const body = await req.json();
    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/collections`, {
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
      { error: 'Failed to process request' },
      { status: 500 }
    );
  }
}

export async function PUT(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const documentId = searchParams.get('document');

    const body = await req.json();
    const url = documentId
      ? `${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/collections/default/documents/${documentId}`
      : `${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/collections`;

    const response = await fetch(url, {
      method: 'PUT',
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
      { error: 'Failed to update document' },
      { status: 500 }
    );
  }
}

export async function DELETE(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const documentId = searchParams.get('document');
    const collectionId = searchParams.get('collection');

    const url = documentId
      ? `${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/collections/${collectionId}/documents/${documentId}`
      : `${process.env.API_URL || 'http://localhost:8000'}/api/v1/knowledge/collections/${collectionId}`;

    const response = await fetch(url, {
      method: 'DELETE',
    });

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    return NextResponse.json({ success: true });
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to delete document' },
      { status: 500 }
    );
  }
}