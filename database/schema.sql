-- Generated from a migrated MySQL database. Install via backend/manage.py.

CREATE TABLE `categories` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(40) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `departments` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(60) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `locations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(60) NOT NULL,
  `active` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `login_throttles` (
  `bucket` varchar(64) NOT NULL,
  `failures` int NOT NULL,
  `expires_at` datetime NOT NULL,
  PRIMARY KEY (`bucket`),
  KEY `ix_login_throttles_expires_at` (`expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `system_settings` (
  `key` varchar(40) NOT NULL,
  `value` int NOT NULL,
  PRIMARY KEY (`key`),
  CONSTRAINT `ck_setting_range` CHECK ((`value` between 0 and 100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `users` (
  `id` int NOT NULL AUTO_INCREMENT,
  `username` varchar(32) NOT NULL,
  `name` varchar(40) NOT NULL,
  `password_hash` varchar(155) NOT NULL,
  `role` varchar(12) NOT NULL,
  `active` tinyint(1) NOT NULL,
  `identity` varchar(12) NOT NULL DEFAULT 'student',
  `department_id` int DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `kind` varchar(10) NOT NULL,
  `status` varchar(12) NOT NULL,
  `title` varchar(100) NOT NULL,
  `description` text NOT NULL,
  `category_id` int NOT NULL,
  `location_id` int NOT NULL,
  `owner_id` int NOT NULL,
  `occurred_at` datetime NOT NULL,
  `created_at` datetime NOT NULL,
  `sample_photo` int DEFAULT NULL,
  `occurred_date` date DEFAULT NULL,
  `review_state` varchar(12) NOT NULL DEFAULT 'approved',
  `disposition` varchar(20) NOT NULL DEFAULT 'active',
  `retained_from` datetime DEFAULT NULL,
  `match_title` text,
  `demo_key` varchar(40) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_items_demo_key` (`demo_key`),
  KEY `ix_items_board` (`status`,`kind`,`occurred_at`),
  KEY `ix_items_category_id` (`category_id`),
  KEY `ix_items_location_id` (`location_id`),
  KEY `ix_items_owner_id` (`owner_id`),
  KEY `ix_items_lifecycle` (`disposition`,`review_state`,`status`,`created_at`),
  FULLTEXT KEY `ix_items_search_ngram` (`title`,`description`) /*!50100 WITH PARSER `ngram` */ ,
  CONSTRAINT `items_ibfk_1` FOREIGN KEY (`category_id`) REFERENCES `categories` (`id`),
  CONSTRAINT `items_ibfk_2` FOREIGN KEY (`location_id`) REFERENCES `locations` (`id`),
  CONSTRAINT `items_ibfk_3` FOREIGN KEY (`owner_id`) REFERENCES `users` (`id`),
  CONSTRAINT `ck_item_kind` CHECK ((`kind` in (_utf8mb4'lost',_utf8mb4'found'))),
  CONSTRAINT `ck_item_status` CHECK ((`status` in (_utf8mb4'open',_utf8mb4'handover',_utf8mb4'returned',_utf8mb4'withdrawn')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `login_sessions` (
  `token_hash` varchar(64) NOT NULL,
  `user_id` int NOT NULL,
  `expires_at` datetime NOT NULL,
  PRIMARY KEY (`token_hash`),
  KEY `ix_login_sessions_expires_at` (`expires_at`),
  KEY `ix_login_sessions_user_id` (`user_id`),
  CONSTRAINT `login_sessions_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `operation_logs` (
  `id` int NOT NULL AUTO_INCREMENT,
  `actor_id` int DEFAULT NULL,
  `action` varchar(32) NOT NULL,
  `target_type` varchar(16) NOT NULL,
  `target_id` int DEFAULT NULL,
  `detail` varchar(120) NOT NULL,
  `ip` varchar(64) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `actor_id` (`actor_id`),
  KEY `target_id` (`target_id`),
  CONSTRAINT `operation_logs_ibfk_1` FOREIGN KEY (`actor_id`) REFERENCES `users` (`id`),
  CONSTRAINT `operation_logs_ibfk_2` FOREIGN KEY (`target_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `claims` (
  `id` int NOT NULL AUTO_INCREMENT,
  `item_id` int NOT NULL,
  `applicant_id` int NOT NULL,
  `description` text NOT NULL,
  `status` varchar(12) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_claims_applicant_id` (`applicant_id`),
  KEY `ix_claims_item_status` (`item_id`,`status`),
  KEY `ix_claims_status` (`status`),
  CONSTRAINT `claims_ibfk_1` FOREIGN KEY (`applicant_id`) REFERENCES `users` (`id`),
  CONSTRAINT `claims_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `ck_claim_status_v2` CHECK ((`status` in (_utf8mb4'pending',_utf8mb4'approved',_utf8mb4'handed_over',_utf8mb4'rejected',_utf8mb4'cancelled',_utf8mb4'completed')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `favorites` (
  `user_id` int NOT NULL,
  `item_id` int NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`user_id`,`item_id`),
  KEY `item_id` (`item_id`),
  CONSTRAINT `favorites_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`),
  CONSTRAINT `favorites_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `item_events` (
  `id` int NOT NULL AUTO_INCREMENT,
  `item_id` int NOT NULL,
  `actor_id` int DEFAULT NULL,
  `action` varchar(24) NOT NULL,
  `note` varchar(300) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `actor_id` (`actor_id`),
  KEY `ix_item_events_item_id` (`item_id`),
  CONSTRAINT `item_events_ibfk_1` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `item_events_ibfk_2` FOREIGN KEY (`actor_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `matches` (
  `id` int NOT NULL AUTO_INCREMENT,
  `lost_id` int NOT NULL,
  `found_id` int NOT NULL,
  `score` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_matches_pair` (`lost_id`,`found_id`),
  KEY `ix_matches_found_id` (`found_id`),
  CONSTRAINT `matches_ibfk_1` FOREIGN KEY (`found_id`) REFERENCES `items` (`id`),
  CONSTRAINT `matches_ibfk_2` FOREIGN KEY (`lost_id`) REFERENCES `items` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `claim_events` (
  `id` int NOT NULL AUTO_INCREMENT,
  `claim_id` int NOT NULL,
  `actor_id` int NOT NULL,
  `status` varchar(12) NOT NULL,
  `note` varchar(300) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `actor_id` (`actor_id`),
  KEY `ix_claim_events_claim_id` (`claim_id`),
  CONSTRAINT `claim_events_ibfk_1` FOREIGN KEY (`actor_id`) REFERENCES `users` (`id`),
  CONSTRAINT `claim_events_ibfk_2` FOREIGN KEY (`claim_id`) REFERENCES `claims` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `media` (
  `id` int NOT NULL AUTO_INCREMENT,
  `item_id` int DEFAULT NULL,
  `claim_id` int DEFAULT NULL,
  `path` varchar(255) NOT NULL,
  `thumbnail_path` varchar(255) DEFAULT NULL,
  `mime` varchar(64) NOT NULL,
  `size` int NOT NULL,
  `sha256` varchar(64) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `claim_id` (`claim_id`),
  UNIQUE KEY `item_id` (`item_id`),
  CONSTRAINT `media_ibfk_1` FOREIGN KEY (`claim_id`) REFERENCES `claims` (`id`),
  CONSTRAINT `media_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `ck_media_parent` CHECK ((((`item_id` is null) and (`claim_id` is not null)) or ((`item_id` is not null) and (`claim_id` is null))))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `notifications` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `event_key` varchar(80) NOT NULL,
  `title` varchar(100) NOT NULL,
  `body` text NOT NULL,
  `item_id` int DEFAULT NULL,
  `claim_id` int DEFAULT NULL,
  `read` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_notifications_event` (`user_id`,`event_key`),
  KEY `claim_id` (`claim_id`),
  KEY `item_id` (`item_id`),
  KEY `ix_notifications_user_id` (`user_id`),
  CONSTRAINT `notifications_ibfk_1` FOREIGN KEY (`claim_id`) REFERENCES `claims` (`id`),
  CONSTRAINT `notifications_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`id`),
  CONSTRAINT `notifications_ibfk_3` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
