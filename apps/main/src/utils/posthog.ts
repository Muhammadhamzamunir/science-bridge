import { PostHog } from 'posthog-node';

export const posthog = new PostHog(process.env.POSTHOG_PROJECT_API_KEY!, {
  host: process.env.POSTHOG_HOST_CAPTURE,
  flushAt: 1,
  flushInterval: 0,
});

process.on('beforeExit', () => posthog.shutdown());
