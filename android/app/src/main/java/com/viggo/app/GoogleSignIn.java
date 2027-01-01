package com.viggo.app;

import android.app.Activity;
import android.os.CancellationSignal;
import android.util.Log;

import androidx.credentials.Credential;
import androidx.credentials.CredentialManager;
import androidx.credentials.CredentialManagerCallback;
import androidx.credentials.CustomCredential;
import androidx.credentials.GetCredentialRequest;
import androidx.credentials.GetCredentialResponse;
import androidx.credentials.exceptions.GetCredentialCancellationException;
import androidx.credentials.exceptions.GetCredentialException;

import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption;
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential;

/**
 * Вход через Google без браузера: системное окно выбора аккаунта поверх приложения.
 * Отдаёт id_token, который проверяет сервер. Пароль Google Viggo не видит.
 */
final class GoogleSignIn {
    interface Result {
        void token(String idToken);

        /** cancelled — человек сам закрыл окно; иначе окно недоступно (нет сервисов Google) и нужен браузер. */
        void fail(boolean cancelled);
    }

    private GoogleSignIn() {}

    static void start(Activity activity, String clientId, String nonce, Result result) {
        try {
            GetSignInWithGoogleOption option = new GetSignInWithGoogleOption.Builder(clientId).setNonce(nonce).build();
            GetCredentialRequest request = new GetCredentialRequest.Builder().addCredentialOption(option).build();
            CredentialManager.create(activity).getCredentialAsync(activity, request, new CancellationSignal(),
                    activity.getMainExecutor(), new Callback(result));
        } catch (RuntimeException e) {
            Log.w("Viggo", "Google: " + e.getClass().getSimpleName());
            result.fail(false);
        }
    }

    private static final class Callback implements CredentialManagerCallback<GetCredentialResponse, GetCredentialException> {
        private final Result result;

        Callback(Result result) {
            this.result = result;
        }

        @Override
        public void onResult(GetCredentialResponse response) {
            Credential c = response.getCredential();
            String token = null;
            if (c instanceof CustomCredential
                    && GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL.equals(c.getType())) {
                try {
                    token = GoogleIdTokenCredential.createFrom(c.getData()).getIdToken();
                } catch (RuntimeException e) {
                    Log.w("Viggo", "Google: " + e.getClass().getSimpleName());
                }
            }
            if (token != null) result.token(token);
            else result.fail(false);
        }

        @Override
        public void onError(GetCredentialException e) {
            String text = String.valueOf(e.getMessage());
            Log.w("Viggo", "Google: " + e.getClass().getSimpleName() + " " + text);
            // Эти сбои Google тоже присылает как отмену, хотя человек ничего не закрывал: тогда нужен браузер
            boolean broken = text.contains("reauth") || text.contains("28444");
            result.fail(e instanceof GetCredentialCancellationException && !broken);
        }
    }
}
