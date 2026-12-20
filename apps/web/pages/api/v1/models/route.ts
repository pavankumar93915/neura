/**
 * Models API Route
 *
 * Purpose: Model management and Syam Skydive integration
 * How it connects: Frontend model selection, NEURA brain configuration
 * What breaks if removed: No model configuration API
 */

import { NextRequest, NextResponse } from 'next/server';

// Default available models
const AVAILABLE_MODELS = {
  gemini: [
    { id: 'gemini-2.5-flash', name: 'Gemini 2.5 Flash', provider: 'google', description: 'Balanced performance and cost' },
    { id: 'gemini-1.5-pro', name: 'Gemini 1.5 Pro', provider: 'google', description: 'High reasoning capability', vision: true },
    { id: 'gemini-2.0-flash-exp', name: 'Gemini 2.0 Flash Experimental', provider: 'google', description: 'Experimental features' },
    { id: 'gemini-flash-latest', name: 'Gemini Flash Latest', provider: 'google', description: 'Fastest Gemini option' },
    { id: 'gemini-flash-lite-latest', name: 'Gemini Flash Lite', provider: 'google', description: 'Lowest cost option' },
  ],
  openai: [
    { id: 'gpt-4', name: 'GPT-4', provider: 'openai', description: 'High reasoning capability' },
    { id: 'gpt-3.5-turbo', name: 'GPT-3.5 Turbo', provider: 'openai', description: 'Fast and cost-effective' },
  ],
  syam_skydive: [
    { id: 'syam-skydive-llama-3.1-8b', name: 'Syam Skydive Llama 3.1 8B', provider: 'syam_skydive', description: 'OpenAI-compatible alternative model', context_length: 16000 },
    { id: 'syam-skydive-mistral-7b', name: 'Syam Skydive Mistral 7B', provider: 'syam_skydive', description: 'Fast inference model' },
  ],
  custom: [] // For user-defined models
};

export async function GET(req: NextRequest) {
  try {
    const url = new URL(req.url);
    const provider = url.searchParams.get('provider');
    const includeConfig = url.searchParams.get('config') === 'true';

    // Build model list
    let models = [];

    if (provider && provider !== 'all') {
      // Return models for specific provider
      models = AVAILABLE_MODELS[provider as keyof typeof AVAILABLE_MODELS] || [];
    } else {
      // Return all models grouped by provider
      models = [
        { provider: 'gemini', models: AVAILABLE_MODELS.gemini },
        { provider: 'openai', models: AVAILABLE_MODELS.openai },
        { provider: 'syam_skydive', models: AVAILABLE_MODELS.syam_skydive },
      ];
    }

    const response = {
      models,
      available_providers: ['gemini', 'openai', 'syam_skydive'],
      current_model: process.env.NEURA_MODEL || 'gemini-2.5-flash',
      skydive_available: process.env.ENABLE_SYAM_SKYDIVE === 'true',
      skydive_config: includeConfig ? {
        base_url: process.env.SYAM_SKYDIVE_BASE_URL || 'https://api.syamskydive.com/v1',
        model_name: process.env.SYAM_SKYDIVE_MODEL_NAME || 'syam-skydive-llama-3.1-8b',
      } : undefined
    };

    return NextResponse.json(response);
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to fetch models' },
      { status: 500 }
    );
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { action, model_config } = body;

    // Handle model configuration
    if (action === 'configure_skydive') {
      // In a real implementation, this would update the .env file or database
      // For now, we just return success
      return NextResponse.json({
        success: true,
        message: 'Syam Skydive configuration updated',
        config: model_config
      });
    }

    if (action === 'set_default') {
      const { model_name } = body;
      return NextResponse.json({
        success: true,
        message: `Default model set to ${model_name}`,
        model: model_name
      });
    }

    return NextResponse.json(
      { error: 'Unknown action' },
      { status: 400 }
    );
  } catch (error) {
    return NextResponse.json(
      { error: 'Failed to process request' },
      { status: 500 }
    );
  }
}