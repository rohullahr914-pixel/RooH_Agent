/** @type {import('next').NextConfig} */
const config = { reactStrictMode: true, distDir: process.env.ROOH_BUILD_DIR || ".next" };
export default config;
