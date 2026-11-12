#!/usr/bin/env node

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const EXPECTED = {
  "beiming-writing": "北冥商业文案总控",
  "beiming-order-triage": "北冥订单识别",
  "beiming-client-liaison": "北冥客户对接",
  "beiming-source-intake": "北冥资料整理",
  "beiming-outline-planning": "北冥大纲规划",
  "beiming-business-plan": "北冥商业计划书",
  "beiming-financing-plan": "北冥融资计划书",
  "beiming-feasibility-study": "北冥可行性研究",
  "beiming-finance-review": "北冥财务复核",
  "beiming-delivery-qa": "北冥交付质检",
};

const failures = [];

for (const [skillId, displayName] of Object.entries(EXPECTED)) {
  const yamlPath = path.join(ROOT, "skills", skillId, "agents", "openai.yaml");
  if (!fs.existsSync(yamlPath)) {
    failures.push(`${skillId}: missing agents/openai.yaml`);
    continue;
  }
  const text = fs.readFileSync(yamlPath, "utf8");
  if (!text.includes(`display_name: "${displayName}"`)) {
    failures.push(`${skillId}: display_name must be ${displayName}`);
  }
  const shortMatch = text.match(/^\s*short_description:\s*"([^"]+)"\s*$/m);
  if (!shortMatch || !/[\u4e00-\u9fff]/.test(shortMatch[1])) {
    failures.push(`${skillId}: short_description must be Chinese`);
  }
  if (!text.includes(`$${skillId}`)) {
    failures.push(`${skillId}: default_prompt must reference $${skillId}`);
  }
  if (!/^\s*allow_implicit_invocation:\s*true\s*$/m.test(text)) {
    failures.push(`${skillId}: implicit invocation must stay enabled`);
  }
}

const report = {
  status: failures.length ? "FAIL" : "PASS",
  checked: Object.keys(EXPECTED).length,
  expected: EXPECTED,
  failures,
};

console.log(JSON.stringify(report, null, 2));
if (failures.length) process.exit(1);
