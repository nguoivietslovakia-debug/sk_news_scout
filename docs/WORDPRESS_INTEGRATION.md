# WordPress ↔ SK Scout

## Today
WordPress (nguoiviet.sk) imports articles from the SK Scout public API
(`GET /api/v1/articles`, status `approved`). SK Scout never learns which
articles went live, so they stay `approved` forever.

## After the audit changes
1. Generate a random key (`openssl rand -hex 32`) and set it as
   `INTEGRATION_API_KEY` in SK Scout `.env`.
2. In the WordPress importer (wherever it calls `wp_insert_post` for a SK Scout
   article), call the function below right after the post is created.
3. When every new post is reported back, set `PUBLIC_INCLUDE_APPROVED=false`
   in SK Scout so the public API only exposes really published articles,
   and let the importer ask for `status=approved` through an authenticated
   endpoint in a later step.

```php
<?php
// WPCode snippet (PHP, run everywhere) or mu-plugin.
// Store the key in wp-config.php: define('NV_SCOUT_KEY', '...');
define('NV_SCOUT_API', 'https://scout.nguoiviet.sk/api/v1/integrations/wordpress/published');

function nv_scout_report_published( int $post_id, string $scout_article_id ): void {
    if ( ! defined( 'NV_SCOUT_KEY' ) || ! $scout_article_id ) {
        return;
    }
    update_post_meta( $post_id, '_nv_scout_id', $scout_article_id );
    update_post_meta( $post_id, '_nv_auto', 1 );
    $response = wp_remote_post( NV_SCOUT_API, array(
        'timeout' => 10,
        'headers' => array(
            'Content-Type'      => 'application/json',
            'X-Integration-Key' => NV_SCOUT_KEY,
        ),
        'body'    => wp_json_encode( array(
            'article_id' => $scout_article_id,
            'wp_post_id' => $post_id,
            'wp_url'     => get_permalink( $post_id ),
        ) ),
    ) );
    if ( is_wp_error( $response ) || wp_remote_retrieve_response_code( $response ) >= 300 ) {
        error_log( 'SK Scout callback failed for post ' . $post_id );
    }
}
```

The endpoint is idempotent: repeating the call for the same article only
updates the stored WordPress URL.
