import jwt
from jwt.algorithms import RSAAlgorithm
import json
import requests
from tenacity import retry, stop_after_attempt, wait_fixed
from fastapi import HTTPException
import redis

class AuthManager:
    def __init__(self, config):
        self.config = config
        self.jwks_uri = config['security']['auth'].get('jwks_uri')
        self.issuer = config['security']['auth']['issuer']
        self.policies = config['security']['rbac_policies']
        self.jwks_cache = {}
        self.redis = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

    def revoke_token(self, jti: str, expires_in: int):
        """Adds a token ID to the blacklist."""
        key = f"blacklist:{jti}"
        self.redis.setex(key, expires_in, "revoked")

    def is_revoked(self, jti: str) -> bool:
        return self.redis.exists(f"blacklist:{jti}") > 0
    
    @retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
    def _fetch_jwks(self):
        """Fetch public keys from Keycloak/Okta with retries."""
        if not self.jwks_uri:
            return None # Fallback to secret mode if not configured
        response = requests.get(self.jwks_uri)
        response.raise_for_status()
        return response.json()

    def _get_public_key(self, token):
        """Extracts the KID from header and finds the matching public key."""
        if not self.jwks_uri:
            return self.config['security']['auth']['secret_key'] # Legacy/Dev mode

        header = jwt.get_unverified_header(token)
        kid = header.get('kid')
        
        if not self.jwks_cache:
            self.jwks_cache = self._fetch_jwks()

        for key in self.jwks_cache.get('keys', []):
            if key['kid'] == kid:
                return RSAAlgorithm.from_jwk(json.dumps(key))
        
        raise HTTPException(status_code=401, detail="Public key not found for token signature")

    def verify_token(self, token: str) -> dict:
        # 1. Standard Signature Verification (Existing Code)
        payload = self.verify_token2(token) 
        # (Copy previous logic here if not using inheritance)
        
        # 2. OPTIMIZATION: Check Blacklist
        jti = payload.get("jti")
        if jti and self.is_revoked(jti):
            raise HTTPException(status_code=401, detail="Token has been revoked.")
            
        return payload


    def verify_token2(self, token: str) -> dict:
        try:
            public_key = self._get_public_key(token)
            
            payload = jwt.decode(
                token,
                key=public_key,
                algorithms=["RS256", "HS256"],
                audience="account", # Validate Audience
                issuer=self.issuer  # Validate Issuer
            )
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token has expired")
        except jwt.InvalidTokenError as e:
            raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")

    def check_access(self, user_roles: list, target_domain: str) -> bool:
        if target_domain not in self.policies:
            return True # Default allow for unknown domains (or change to deny)
        
        allowed = self.policies[target_domain]
        # Check if user has at least one allowed role
        return not set(user_roles).isdisjoint(allowed)