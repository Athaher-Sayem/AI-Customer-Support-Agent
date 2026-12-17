<?php

return [
    'default' => env('DB_CONNECTION', 'mysql'),
    'connections' => [
        'mysql' => ['driver' => 'mysql', 'database' => env('DB_DATABASE', 'shop')],
    ],
];
