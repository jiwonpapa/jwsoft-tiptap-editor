<?php

namespace Plugins\Jwsoft\TiptapEditor\Services;

use DOMElement;

/** Structural validation of canonical image, media and social figures. */
trait CanonicalFigures
{
    /** @param array<string, mixed> $policy */
    private function normalizeImageFigure(DOMElement $element, array $policy): void
    {
        $classes = preg_split('/\s+/u', trim($element->getAttribute('class'))) ?: [];
        if (! in_array('jw-image', $classes, true)) {
            return;
        }

        $alignments = array_values(array_intersect($classes, [
            'jw-image-align-left', 'jw-image-align-center', 'jw-image-align-right',
        ]));
        $sizes = array_values(array_intersect($classes, array_filter(
            $policy['classTokens']['image'],
            static fn (string $token): bool => str_starts_with($token, 'jw-image-size-'),
        )));
        $children = [];
        foreach ($element->childNodes as $child) {
            if ($child instanceof DOMElement) {
                $children[] = $child;
            }
        }
        $image = $children[0] ?? null;
        $caption = $children[1] ?? null;
        $valid = count($alignments) === 1
            && count($sizes) === 1
            && count($children) <= 2
            && $image instanceof DOMElement
            && $image->tagName === 'img'
            && $this->isAllowedUrl($image->getAttribute('src'), $policy['media'], true)
            && ($caption === null || $caption->tagName === 'figcaption');
        if ($valid) {
            return;
        }

        $classes = array_values(array_filter(
            $classes,
            static fn (string $class): bool => ! str_starts_with($class, 'jw-image'),
        ));
        if ($classes === []) {
            $element->removeAttribute('class');
        } else {
            $element->setAttribute('class', implode(' ', $classes));
        }
    }

    private function normalizeMediaFigure(DOMElement $element): void
    {
        $classes = preg_split('/\s+/u', trim($element->getAttribute('class'))) ?: [];
        $providers = array_values(array_intersect(
            $classes,
            ['jw-media-youtube', 'jw-media-vimeo', 'jw-media-mp4'],
        ));
        if (! in_array('jw-media', $classes, true) || count($providers) !== 1) {
            return;
        }

        $source = $element->getElementsByTagName('a')->item(0);
        $provider = substr($providers[0], strlen('jw-media-'));
        $valid = $source instanceof DOMElement
            && in_array('jw-media-source', preg_split('/\s+/u', trim($source->getAttribute('class'))) ?: [], true)
            && $this->isAllowedMediaFigureUrl($source->getAttribute('href'), $provider);
        if ($valid) {
            return;
        }

        $classes = array_values(array_filter(
            $classes,
            static fn (string $class): bool => ! str_starts_with($class, 'jw-media'),
        ));
        if ($classes === []) {
            $element->removeAttribute('class');
        } else {
            $element->setAttribute('class', implode(' ', $classes));
        }
    }

    private function isAllowedMediaFigureUrl(string $url, string $provider): bool
    {
        $url = trim($url);
        if ($url === '' || str_starts_with($url, '//')) {
            return false;
        }
        $parts = parse_url($url);
        if ($parts === false) {
            return false;
        }
        $relative = str_starts_with($url, '/');
        if (! $relative && strtolower((string) ($parts['scheme'] ?? '')) !== 'https') {
            return false;
        }
        if (($parts['user'] ?? '') !== '' || ($parts['pass'] ?? '') !== '') {
            return false;
        }

        $host = strtolower((string) ($parts['host'] ?? ''));
        $host = preg_replace('/^www\./', '', $host) ?? $host;
        $path = (string) ($parts['path'] ?? '');
        if ($provider === 'youtube') {
            $id = '';
            if ($host === 'youtu.be') {
                $id = explode('/', trim($path, '/'))[0];
            } elseif (in_array($host, ['youtube.com', 'm.youtube.com', 'music.youtube.com'], true)) {
                $segments = explode('/', trim($path, '/'));
                if ($segments[0] === 'watch') {
                    parse_str((string) ($parts['query'] ?? ''), $query);
                    $id = (string) ($query['v'] ?? '');
                } elseif (in_array($segments[0], ['embed', 'shorts', 'live'], true)) {
                    $id = $segments[1] ?? '';
                }
            }

            return preg_match('/^[A-Za-z0-9_-]{11}$/', $id) === 1;
        }
        if ($provider === 'vimeo') {
            if (! in_array($host, ['vimeo.com', 'player.vimeo.com'], true)) {
                return false;
            }
            $segments = explode('/', trim($path, '/'));
            $id = $host === 'player.vimeo.com' && $segments[0] === 'video'
                ? ($segments[1] ?? '')
                : $segments[0];

            return preg_match('/^[0-9]{5,12}$/', $id) === 1;
        }
        if ($provider === 'mp4') {
            return str_ends_with(strtolower($path), '.mp4')
                || preg_match('#^/api/plugins/jwsoft-tiptap-editor/media/[a-f0-9]{12}$#', $path) === 1;
        }

        return false;
    }

    private function normalizeCardFigure(DOMElement $element): void
    {
        $classes = preg_split('/\s+/u', trim($element->getAttribute('class'))) ?: [];
        $providerClasses = [
            'jw-card-generic', 'jw-card-instagram', 'jw-card-x',
            'jw-card-tiktok', 'jw-card-facebook', 'jw-card-threads',
        ];
        $providers = array_values(array_intersect($classes, $providerClasses));
        if (! in_array('jw-card', $classes, true) || count($providers) !== 1) {
            return;
        }
        $link = $element->getElementsByTagName('a')->item(0);
        $provider = substr($providers[0], strlen('jw-card-'));
        $strong = $element->getElementsByTagName('strong')->item(0);
        $valid = $link instanceof DOMElement
            && $strong instanceof DOMElement
            && trim($strong->textContent) !== ''
            && in_array('jw-card-link', preg_split('/\s+/u', trim($link->getAttribute('class'))) ?: [], true)
            && $this->isAllowedCardUrl($link->getAttribute('href'), $provider);

        $image = $element->getElementsByTagName('img')->item(0);
        if ($valid && $image instanceof DOMElement) {
            $linkHost = strtolower((string) parse_url($link->getAttribute('href'), PHP_URL_HOST));
            $imageHost = strtolower((string) parse_url($image->getAttribute('src'), PHP_URL_HOST));
            $valid = in_array('jw-card-image', preg_split('/\s+/u', trim($image->getAttribute('class'))) ?: [], true)
                && $imageHost !== ''
                && $imageHost === $linkHost
                && strtolower((string) parse_url($image->getAttribute('src'), PHP_URL_SCHEME)) === 'https';
        }

        if ($valid) {
            $link->setAttribute('target', '_blank');
            $link->setAttribute('rel', 'noopener noreferrer');

            return;
        }

        $nodes = [$element];
        foreach ($element->getElementsByTagName('*') as $descendant) {
            $nodes[] = $descendant;
        }
        foreach ($nodes as $node) {
            if (! $node->hasAttribute('class')) {
                continue;
            }
            $nodeClasses = preg_split('/\s+/u', trim($node->getAttribute('class'))) ?: [];
            $nodeClasses = array_values(array_filter(
                $nodeClasses,
                static fn (string $class): bool => ! str_starts_with($class, 'jw-card'),
            ));
            if ($nodeClasses === []) {
                $node->removeAttribute('class');
            } else {
                $node->setAttribute('class', implode(' ', $nodeClasses));
            }
        }
    }

    private function isAllowedCardUrl(string $url, string $provider): bool
    {
        $url = trim($url);
        $parts = parse_url($url);
        if ($parts === false
            || strtolower((string) ($parts['scheme'] ?? '')) !== 'https'
            || ($parts['user'] ?? '') !== ''
            || ($parts['pass'] ?? '') !== ''
            || isset($parts['port'])
            || ! isset($parts['host'])) {
            return false;
        }
        $host = strtolower(rtrim((string) $parts['host'], '.'));
        $domains = match ($provider) {
            'instagram' => ['instagram.com'],
            'x' => ['x.com', 'twitter.com'],
            'tiktok' => ['tiktok.com'],
            'facebook' => ['facebook.com', 'fb.watch'],
            'threads' => ['threads.net'],
            'generic' => [],
            default => null,
        };
        if ($domains === null) {
            return false;
        }
        if ($provider === 'generic') {
            return $host !== '';
        }
        foreach ($domains as $domain) {
            if ($host === $domain || str_ends_with($host, '.'.$domain)) {
                return true;
            }
        }

        return false;
    }
}
