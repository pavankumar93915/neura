/**
 * Files API Route
 *
 * Purpose: REST API for file upload and management
 * How it connects: Frontend files page
 * What breaks if removed: No file management API
 */

import { NextRequest, NextResponse } from 'next/server';

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const fileId = searchParams.get('id');
    const searchQuery = searchParams.get('q');

    let url = `${process.env.API_URL || 'http://localhost:8000'}/api/v1/files`;
    if (searchQuery) {
      url = `${url}/search?q=${encodeURIComponent(searchQuery)}`;
    } else if (fileId) {
      url = `${url}/${fileId}`;
    }

    const response = await fetch(url);

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to fetch files' },
      { status: 500 }
    );
  }
}

export async function POST(req: NextRequest) {
  try {
    const formData = await req.formData();

    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/files/upload`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to upload file' },
      { status: 500 }
    );
  }
}

export async function DELETE(req: NextRequest) {
  try {
    const { searchParams } = req.nextUrl.searchParams;
    const fileId = searchParams.get('id');

    if (!fileId) {
      return NextResponse.json(
        { error: 'File ID is required' },
        { status: 400 }
      );
    }

    const response = await fetch(`${process.env.API_URL || 'http://localhost:8000'}/api/v1/files/${fileId}`, {
      method: 'DELETE',
    });

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    return NextResponse.json({ success: true });
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to delete file' },
      { status: 500 }
    );
  }
}