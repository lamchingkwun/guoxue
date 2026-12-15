import {defineConfig} from '@playwright/test';
import {existsSync, mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const python = process.env.E2E_PYTHON || (existsSync('../.venv/Scripts/python.exe') ? join('.venv','Scripts','python.exe') : 'python');
const root = 'http://127.0.0.1:18788';
const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const data = process.env.E2E_SANDBOX || mkdtempSync(join(tmpdir(),'suanmin-e2e-'));
process.env.E2E_SANDBOX = data;
export default defineConfig({
  testDir: './e2e',
  workers: 1,
  retries: 0,
  timeout: 45000,
  expect: {timeout:10000},
  reporter: 'line',
  use: {
    baseURL: root, locale:'zh-CN', timezoneId:'Asia/Hong_Kong',
    viewport:{width:1366,height:890}, serviceWorkers:'block',
    launchOptions: existsSync(chrome) ? {executablePath:chrome} : {},
    screenshot:'only-on-failure',
  },
  webServer: {
    command: '"' + python + '" -m uvicorn backend.main:app --host 127.0.0.1 --port 18788 --log-level warning',
    cwd:'..', url:root + '/api/ready', reuseExistingServer:false, timeout:100000,
    env:{APP_DATA_DIR:data, APP_OFFLINE:'true', APP_ENABLE_SYNC:'true',APP_PUBLIC:'true',
      LLM_INHERIT_CODEX:'false', TRACE_INCLUDE_CONTENT:'false', REQUESTS_PER_MINUTE:'800'},
  },
});
