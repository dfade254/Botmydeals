import type { ExpoConfig } from 'expo/config';
import brand from './brand.json';

const config: ExpoConfig = {
  name: brand.name,
  slug: brand.slug,
  scheme: brand.slug,
  version: '0.1.0',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'dark',
  backgroundColor: '#16131C',
  android: {
    package: brand.appId,
    versionCode: 1,
    // Off on purpose: Android would otherwise copy chats to the user's Google account.
    allowBackup: false,
    adaptiveIcon: { foregroundImage: './assets/icon-foreground.png', backgroundColor: '#241D30' },
    // The app never records, reads shared files or draws over others; libraries ask anyway.
    blockedPermissions: [
      'android.permission.RECORD_AUDIO',
      'android.permission.READ_EXTERNAL_STORAGE',
      'android.permission.WRITE_EXTERNAL_STORAGE',
      'android.permission.SYSTEM_ALERT_WINDOW',
    ],
  },
  ios: {
    bundleIdentifier: brand.appId,
    supportsTablet: false,
    infoPlist: { ITSAppUsesNonExemptEncryption: false },
  },
  web: { bundler: 'metro', output: 'single' },
  plugins: [
    ['expo-build-properties', {
      android: {
        minSdkVersion: 26,
        // The AI engines only run on 64-bit phones.
        buildArchs: ['arm64-v8a'],
        // Release builds strip code nothing seems to use. The engines are called from native code, so keep them.
        extraProguardRules: [
          '-keep class com.rnllama.** { *; }',
          '-keep class com.eko.** { *; }',
          '-keep class com.swmansion.rnexecutorch.** { *; }',
          '-keep class org.pytorch.executorch.** { *; }',
          '-keep class com.facebook.jni.** { *; }',
        ].join('\n'),
      },
      ios: { deploymentTarget: '17.0' },
    }],
    ['expo-splash-screen', { image: './assets/icon-foreground.png', imageWidth: 180, backgroundColor: '#16131C' }],
    ['llama.rn', { enableEntitlements: true, forceCxx20: true, enableOpenCLAndHexagon: true }],
    '@kesha-antonov/react-native-background-downloader',
  ],
};

export default config;
