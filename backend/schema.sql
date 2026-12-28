-- MySQL table definitions exported from knowledge_library_refactor.
-- Schema only: no rows or current AUTO_INCREMENT counters.
-- Select an empty target database before running this file.

CREATE TABLE `categories` (
  `cid` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `description` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`cid`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `library_shelf_appearance` (
  `id` int NOT NULL AUTO_INCREMENT,
  `space` varchar(20) NOT NULL,
  `category_id` int NOT NULL,
  `style` varchar(20) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `space` (`space`,`category_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `tags` (
  `tid` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `description` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`tid`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `users` (
  `uid` int NOT NULL AUTO_INCREMENT,
  `username` varchar(50) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `email` varchar(100) NOT NULL,
  `role` varchar(20) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`uid`),
  UNIQUE KEY `username` (`username`),
  UNIQUE KEY `email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `assistant_conversations` (
  `id` varchar(32) NOT NULL,
  `owner_id` int NOT NULL,
  `title` varchar(80) NOT NULL,
  `turns` int NOT NULL,
  `messages` json NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_assistant_conversations_owner_id` (`owner_id`),
  CONSTRAINT `assistant_conversations_ibfk_1` FOREIGN KEY (`owner_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `assistant_quizzes` (
  `id` varchar(32) NOT NULL,
  `owner_id` int NOT NULL,
  `title` varchar(100) NOT NULL,
  `scope` json NOT NULL,
  `sources` json NOT NULL,
  `questions` json NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_assistant_quizzes_owner_id` (`owner_id`),
  CONSTRAINT `assistant_quizzes_ibfk_1` FOREIGN KEY (`owner_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `knowledge` (
  `kid` int NOT NULL AUTO_INCREMENT,
  `title` varchar(255) NOT NULL,
  `content` text NOT NULL,
  `summary` text,
  `category_id` int NOT NULL,
  `created_by` int NOT NULL,
  `keyword` varchar(255) DEFAULT NULL,
  `status` varchar(20) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`kid`),
  KEY `category_id` (`category_id`),
  KEY `created_by` (`created_by`),
  CONSTRAINT `knowledge_ibfk_1` FOREIGN KEY (`category_id`) REFERENCES `categories` (`cid`),
  CONSTRAINT `knowledge_ibfk_2` FOREIGN KEY (`created_by`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `personal_categories` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `name` varchar(100) NOT NULL,
  `color` varchar(7) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `user_id` (`user_id`,`name`),
  KEY `ix_personal_categories_user_id` (`user_id`),
  CONSTRAINT `personal_categories_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `planet_settings` (
  `category_id` int NOT NULL,
  `visible` tinyint(1) NOT NULL,
  `style` varchar(20) NOT NULL,
  `position` int NOT NULL,
  PRIMARY KEY (`category_id`),
  CONSTRAINT `planet_settings_ibfk_1` FOREIGN KEY (`category_id`) REFERENCES `categories` (`cid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `space_events` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `action` varchar(50) NOT NULL,
  `detail` text NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `user_id` (`user_id`),
  CONSTRAINT `space_events_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `user_appearance` (
  `user_id` int NOT NULL,
  `exposure` float NOT NULL,
  `theme` varchar(20) NOT NULL,
  `custom_color` varchar(7) NOT NULL,
  `paused` tinyint(1) NOT NULL,
  `reduced_motion` tinyint(1) NOT NULL,
  PRIMARY KEY (`user_id`),
  CONSTRAINT `user_appearance_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `user_sessions` (
  `session_id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `token_hash` varchar(64) NOT NULL,
  `expires_at` datetime NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`session_id`),
  UNIQUE KEY `token_hash` (`token_hash`),
  KEY `user_id` (`user_id`),
  CONSTRAINT `user_sessions_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `documents` (
  `did` int NOT NULL AUTO_INCREMENT,
  `knowledge_id` int NOT NULL,
  `source_type` varchar(50) DEFAULT NULL,
  `source_name` varchar(255) DEFAULT NULL,
  `source_url` varchar(500) DEFAULT NULL,
  `file_name` varchar(255) DEFAULT NULL,
  `file_path` varchar(500) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`did`),
  KEY `knowledge_id` (`knowledge_id`),
  CONSTRAINT `documents_ibfk_1` FOREIGN KEY (`knowledge_id`) REFERENCES `knowledge` (`kid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `knowledge_moderation` (
  `knowledge_id` int NOT NULL,
  `hidden` tinyint(1) NOT NULL,
  `reason` varchar(500) NOT NULL,
  PRIMARY KEY (`knowledge_id`),
  CONSTRAINT `knowledge_moderation_ibfk_1` FOREIGN KEY (`knowledge_id`) REFERENCES `knowledge` (`kid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `knowledge_tags` (
  `knowledge_id` int NOT NULL,
  `tag_id` int NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`knowledge_id`,`tag_id`),
  KEY `tag_id` (`tag_id`),
  CONSTRAINT `knowledge_tags_ibfk_1` FOREIGN KEY (`knowledge_id`) REFERENCES `knowledge` (`kid`),
  CONSTRAINT `knowledge_tags_ibfk_2` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`tid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `personal_entries` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `category_id` int NOT NULL,
  `knowledge_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `user_id` (`user_id`,`knowledge_id`),
  KEY `category_id` (`category_id`),
  KEY `ix_personal_entries_user_id` (`user_id`),
  KEY `ix_personal_entries_knowledge_id` (`knowledge_id`),
  CONSTRAINT `personal_entries_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`),
  CONSTRAINT `personal_entries_ibfk_2` FOREIGN KEY (`category_id`) REFERENCES `personal_categories` (`id`),
  CONSTRAINT `personal_entries_ibfk_3` FOREIGN KEY (`knowledge_id`) REFERENCES `knowledge` (`kid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `personal_links` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `source_id` int NOT NULL,
  `target_id` int NOT NULL,
  `relation` varchar(30) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `user_id` (`user_id`,`source_id`,`target_id`),
  KEY `source_id` (`source_id`),
  KEY `target_id` (`target_id`),
  KEY `ix_personal_links_user_id` (`user_id`),
  CONSTRAINT `personal_links_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`),
  CONSTRAINT `personal_links_ibfk_2` FOREIGN KEY (`source_id`) REFERENCES `knowledge` (`kid`),
  CONSTRAINT `personal_links_ibfk_3` FOREIGN KEY (`target_id`) REFERENCES `knowledge` (`kid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `update_logs` (
  `log_id` int NOT NULL AUTO_INCREMENT,
  `knowledge_id` int NOT NULL,
  `user_id` int NOT NULL,
  `action_type` varchar(20) NOT NULL,
  `old_value` text,
  `new_value` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`log_id`),
  KEY `knowledge_id` (`knowledge_id`),
  KEY `user_id` (`user_id`),
  CONSTRAINT `update_logs_ibfk_1` FOREIGN KEY (`knowledge_id`) REFERENCES `knowledge` (`kid`),
  CONSTRAINT `update_logs_ibfk_2` FOREIGN KEY (`user_id`) REFERENCES `users` (`uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
